"""services-query.yaml nested stack: lakerunner query-api and query-worker services.

query-api is the public-facing query endpoint and attaches to the shared ALB
via a TargetGroup + ListenerRule. query-worker is internal; query-api reaches
it through task-to-task SG traffic on its task port.
"""

from troposphere import (
    GetAtt,
    Output,
    Parameter,
    Ref,
    Sub,
    Template,
)
from troposphere.ecs import Environment, Secret
from troposphere.servicediscovery import (
    DnsConfig,
    DnsRecord,
    Service as DiscoveryService,
)

from cardinal_cfn.children import services_common
from cardinal_cfn.defaults import load_defaults
from cardinal_cfn.images import add_image_override
from cardinal_cfn.parameters import (
    add_install_id_parameters,
    add_parameter_group_metadata,
)


def build() -> Template:
    t = Template()
    t.set_description(
        "Cardinal services-query: lakerunner query-api (ALB-attached) and "
        "query-worker (internal) ECS services."
    )

    defaults = load_defaults()
    api_cfg = defaults["services"]["lakerunner-query-api"]
    worker_cfg = defaults["services"]["lakerunner-query-worker"]
    worker_port = int(worker_cfg["ingress"]["port"])
    api_container_port = int(api_cfg["ingress"]["container_port"])
    api_health_path = api_cfg["ingress"].get("health_check_path", "/healthz")

    add_install_id_parameters(t)

    # ---------------------------------------------------------------------
    # Cross-stack inputs (forwarded from root)
    # ---------------------------------------------------------------------
    t.add_parameter(Parameter("ClusterArn", Type="String", Description="ECS cluster ARN."))
    t.add_parameter(Parameter("ClusterName", Type="String", Description="ECS cluster name."))
    t.add_parameter(
        Parameter(
            "TaskSecurityGroupId",
            Type="AWS::EC2::SecurityGroup::Id",
            Description="ECS task security group ID from the cluster stack.",
        )
    )
    t.add_parameter(
        Parameter("ExecutionRoleArn", Type="String", Description="ECS task execution role ARN.")
    )
    t.add_parameter(
        Parameter("TaskRoleArn", Type="String", Description="ECS task role ARN (shared across all services).")
    )
    t.add_parameter(
        Parameter(
            "PrivateSubnetsCsv",
            Type="String",
            Description="Comma-separated private subnet IDs.",
        )
    )
    t.add_parameter(
        Parameter("HttpsListenerArn", Type="String", Description="ARN of the ALB HTTPS listener.")
    )
    t.add_parameter(
        Parameter("VpcId", Type="AWS::EC2::VPC::Id", Description="VPC ID (forwarded from root).")
    )
    t.add_parameter(
        Parameter(
            "ServiceNamespaceId",
            Type="String",
            Description="Cloud Map private DNS namespace ID for in-cluster service discovery.",
        )
    )
    t.add_parameter(Parameter("DbEndpoint", Type="String", Description="RDS endpoint hostname."))
    t.add_parameter(Parameter("DbPort", Type="String", Default="5432", Description="RDS port."))
    t.add_parameter(
        Parameter("DbSecretArn", Type="String", Description="ARN of the DB master secret.")
    )
    t.add_parameter(
        Parameter("BucketName", Type="String", Description="Name of the ingest S3 bucket.")
    )
    t.add_parameter(
        Parameter(
            "LicenseSecretArn",
            Type="String",
            Description="ARN of the license Secrets Manager secret.",
        )
    )
    t.add_parameter(
        Parameter(
            "SelfTelemetryEndpoint",
            Type="String",
            Default="",
            Description="OTLP gRPC URL for the in-cluster otel-collector. Empty when SelfTelemetry is disabled.",
        )
    )
    t.add_parameter(
        Parameter(
            "SelfTelemetryEnabled",
            Type="String",
            Default="false",
            AllowedValues=["true", "false"],
            Description="ENABLE_OTLP_TELEMETRY flag for lakerunner containers in this tier.",
        )
    )

    # MigrationComplete is unused inside this stack on purpose. The root passes
    # the migration-stack output through this parameter; CloudFormation cannot
    # render this nested stack until the migration stack finishes producing
    # that output, so depending on the parameter is enough — no explicit
    # DependsOn is needed inside the stack.
    t.add_parameter(
        Parameter(
            "MigrationComplete",
            Type="String",
            Description=(
                "Sentinel forwarded from the migration stack output. Forces this "
                "stack to wait for migration to finish; not used inside the stack."
            ),
        )
    )

    # ---------------------------------------------------------------------
    # Image override
    # ---------------------------------------------------------------------
    image_ref = add_image_override(
        t,
        name="LakerunnerImage",
        default=defaults["images"]["lakerunner"],
        description="Container image for all lakerunner services in this tier.",
    )

    # ---------------------------------------------------------------------
    # Per-service tunables (defaults from cardinal-defaults.yaml)
    # ---------------------------------------------------------------------
    t.add_parameter(
        Parameter(
            "QueryApiReplicas",
            Type="Number",
            Default=str(api_cfg["replicas"]),
            Description="Desired replicas for lakerunner-query-api.",
        )
    )
    t.add_parameter(
        Parameter(
            "QueryApiCpu",
            Type="String",
            Default=str(api_cfg["cpu"]),
            Description="Fargate CPU units for lakerunner-query-api.",
        )
    )
    t.add_parameter(
        Parameter(
            "QueryApiMemory",
            Type="String",
            Default=str(api_cfg["memory_mib"]),
            Description="Fargate memory (MiB) for lakerunner-query-api.",
        )
    )
    t.add_parameter(
        Parameter(
            "QueryWorkerReplicas",
            Type="Number",
            Default=str(worker_cfg["replicas"]),
            Description="Desired replicas for lakerunner-query-worker.",
        )
    )
    t.add_parameter(
        Parameter(
            "QueryWorkerCpu",
            Type="String",
            Default=str(worker_cfg["cpu"]),
            Description="Fargate CPU units for lakerunner-query-worker.",
        )
    )
    t.add_parameter(
        Parameter(
            "QueryWorkerMemory",
            Type="String",
            Default=str(worker_cfg["memory_mib"]),
            Description="Fargate memory (MiB) for lakerunner-query-worker.",
        )
    )
    t.add_parameter(
        Parameter(
            "QueryWorkerEphemeralStorage",
            Type="Number",
            Default=str(worker_cfg["ephemeral_storage_gib"]),
            MinValue=21,
            MaxValue=200,
            Description="Fargate ephemeral storage (GiB, 21-200) for lakerunner-query-worker.",
        )
    )

    # ---------------------------------------------------------------------
    # Console parameter grouping
    # ---------------------------------------------------------------------
    add_parameter_group_metadata(
        t,
        groups=[
            {
                "label": "Cross-stack inputs",
                "parameters": [
                    "InstallIdShort",
                    "InstallIdLong",
                    "ClusterArn",
                    "TaskSecurityGroupId",
                    "ExecutionRoleArn",
                    "TaskRoleArn",
                    "PrivateSubnetsCsv",
                    "HttpsListenerArn",
                    "VpcId",
                    "DbEndpoint",
                    "DbPort",
                    "DbSecretArn",
                    "BucketName",
                    "LicenseSecretArn",
                    "MigrationComplete",
                ],
            },
            {
                "label": "Query API tunables",
                "parameters": ["QueryApiReplicas", "QueryApiCpu", "QueryApiMemory"],
            },
            {
                "label": "Query Worker tunables",
                "parameters": [
                    "QueryWorkerReplicas",
                    "QueryWorkerCpu",
                    "QueryWorkerMemory",
                    "QueryWorkerEphemeralStorage",
                ],
            },
            {
                "label": "Image overrides",
                "parameters": ["LakerunnerImage"],
            },
        ],
    )

    # ---------------------------------------------------------------------
    # Per-service shared environment / secrets / IAM
    # ---------------------------------------------------------------------
    base_env = [
        Environment(Name="LRDB_HOST", Value=Ref("DbEndpoint")),
        Environment(Name="LRDB_PORT", Value=Ref("DbPort")),
        Environment(Name="LRDB_DBNAME", Value="lakerunner"),
        Environment(Name="LRDB_SSLMODE", Value="require"),
        Environment(Name="LRDB_S3_BUCKET", Value=Ref("BucketName")),
        Environment(Name="CONFIGDB_HOST", Value=Ref("DbEndpoint")),
        Environment(Name="CONFIGDB_PORT", Value=Ref("DbPort")),
        Environment(Name="CONFIGDB_DBNAME", Value="configdb"),
        Environment(Name="CONFIGDB_SSLMODE", Value="require"),
    ]

    base_secrets = [
        Secret(Name="LRDB_USER", ValueFrom=Sub("${DbSecretArn}:username::")),
        Secret(Name="LRDB_PASSWORD", ValueFrom=Sub("${DbSecretArn}:password::")),
        Secret(Name="CONFIGDB_USER", ValueFrom=Sub("${DbSecretArn}:username::")),
        Secret(Name="CONFIGDB_PASSWORD", ValueFrom=Sub("${DbSecretArn}:password::")),
        Secret(Name="LICENSE_DATA", ValueFrom=Ref("LicenseSecretArn")),
    ]

    # ---------------------------------------------------------------------
    # query-worker (built first so query-api can reference its ECS Service
    # name in QUERY_WORKER_SERVICE_NAME for ECS-based worker discovery).
    # ---------------------------------------------------------------------
    worker_lg = t.add_resource(services_common.build_log_group(service_key="query-worker"))

    worker_env = (
        list(base_env)
        + services_common.lakerunner_otel_env(service_key="query-worker")
        + _service_specific_env(worker_cfg)
    )
    worker_task = t.add_resource(
        services_common.build_task_definition(
            service_key="query-worker",
            image_ref=image_ref,
            cpu=Ref("QueryWorkerCpu"),
            memory_mib=Ref("QueryWorkerMemory"),
            command=worker_cfg.get("command"),
            execution_role_arn_param="ExecutionRoleArn",
            task_role_arn=Ref("TaskRoleArn"),
            environment=worker_env,
            secrets=base_secrets,
            log_group_ref=worker_lg,
            ephemeral_storage_gib=Ref("QueryWorkerEphemeralStorage"),
        )
    )
    worker_service = t.add_resource(
        services_common.build_ecs_service(
            service_key="query-worker",
            cluster_arn_param="ClusterArn",
            task_definition_ref=worker_task,
            desired_count=Ref("QueryWorkerReplicas"),
            subnets_csv_param="PrivateSubnetsCsv",
            security_group_id_param="TaskSecurityGroupId",
            container_name="query-worker",
            # Build-time "lakerunner_capacity" knob (default "fallback": Base=1
            # guarantees the first NEW task of a rolling upgrade lands on
            # on-demand even in a transient FARGATE_SPOT shortage, while the
            # remaining scale-out replicas stay spot-weighted ~85-90% spot;
            # "ondemand" disables spot on the lakerunner side).
            capacity=defaults.get("lakerunner_capacity", "ondemand"),
        )
    )

    # query-api reaches query-worker on its task port over the shared task SG.
    # No SecurityGroupIngress resource is created here -- the customer-supplied
    # TaskSgId already permits task-to-task ingress (TCP 0-65535 from self),
    # per docs/operations/required-roles.md. The lakerunner stack does not
    # create or mutate SGs; mutating one would require the deployer principal
    # to hold ec2:AuthorizeSecurityGroupIngress on a customer-managed SG.

    # ---------------------------------------------------------------------
    # query-api
    # ---------------------------------------------------------------------
    api_lg = t.add_resource(services_common.build_log_group(service_key="query-api"))

    # query-api uses ECS API to discover live query-worker tasks.
    api_env = (
        list(base_env)
        + services_common.lakerunner_otel_env(service_key="query-api")
        + _service_specific_env(api_cfg)
    ) + [
        Environment(Name="EXECUTION_ENVIRONMENT", Value="ecs"),
        Environment(Name="QUERY_WORKER_CLUSTER_NAME", Value=Ref("ClusterName")),
        Environment(Name="QUERY_WORKER_SERVICE_NAME", Value=GetAtt(worker_service, "Name")),
        Environment(Name="QUERY_WORKER_PORT", Value=str(worker_port)),
        # lakerunner v1.39 serves /healthz on a dedicated health server (port
        # 8090, env HEALTH_CHECK_PORT) — no longer on the API port. Set it
        # explicitly (it's the default) and probe it from the ALB below.
        Environment(Name="HEALTH_CHECK_PORT", Value="8090"),
    ]
    api_tg = t.add_resource(
        services_common.build_target_group(
            service_key="query-api",
            vpc_id_param="VpcId",
            port=api_container_port,
            health_check_path=api_health_path,
            health_check_port=8090,
        )
    )
    # The binary serves /api/v1/{logs,metrics,spans,promql,logql}/... plus
    # /api/v1/{ping,services,features}. An ALB listener-rule condition caps
    # path-pattern values at 5, so route them through two rules sharing the
    # query-api target group.
    api_listener_rule = t.add_resource(
        services_common.build_listener_rule(
            service_key="query-api",
            target_group_ref=api_tg,
            listener_arn_param="HttpsListenerArn",
            path_patterns=[
                "/api/v1/logs/*",
                "/api/v1/metrics/*",
                "/api/v1/spans/*",
                "/api/v1/promql/*",
                "/api/v1/logql/*",
            ],
        )
    )
    api_listener_rule_extra = t.add_resource(
        services_common.build_listener_rule(
            service_key="query-api-extra",
            target_group_ref=api_tg,
            listener_arn_param="HttpsListenerArn",
            path_patterns=[
                "/api/v1/ping",
                "/api/v1/services",
                "/api/v1/features",
            ],
        )
    )
    api_task = t.add_resource(
        services_common.build_task_definition(
            service_key="query-api",
            image_ref=image_ref,
            cpu=Ref("QueryApiCpu"),
            memory_mib=Ref("QueryApiMemory"),
            command=api_cfg.get("command"),
            execution_role_arn_param="ExecutionRoleArn",
            task_role_arn=Ref("TaskRoleArn"),
            environment=api_env,
            secrets=base_secrets,
            log_group_ref=api_lg,
            container_port=api_container_port,
            health_check_port=8090,
        )
    )
    # Register query-api in Cloud Map so other services in the cluster can
    # reach it at http://query-api.<namespace>:<port> without going through
    # the ALB (alert-evaluator does this).
    api_discovery = t.add_resource(
        DiscoveryService(
            "QueryApiDiscoveryService",
            Name="query-api",
            NamespaceId=Ref("ServiceNamespaceId"),
            DnsConfig=DnsConfig(
                DnsRecords=[DnsRecord(Type="A", TTL="10")],
                RoutingPolicy="MULTIVALUE",
            ),
        )
    )
    api_service = t.add_resource(
        services_common.build_ecs_service(
            service_key="query-api",
            cluster_arn_param="ClusterArn",
            task_definition_ref=api_task,
            desired_count=Ref("QueryApiReplicas"),
            subnets_csv_param="PrivateSubnetsCsv",
            security_group_id_param="TaskSecurityGroupId",
            target_group_ref=api_tg,
            container_name="query-api",
            container_port=api_container_port,
            service_registry_ref=api_discovery,
            listener_rule_refs=[api_listener_rule],
            # Fixed-size API tier (default 2 replicas, not autoscaled): pure
            # on-demand FARGATE so every replica places during a rolling upgrade.
            capacity="ondemand",
            # Margin for the health server (8090) to come up before the ALB
            # starts failing the task.
            health_check_grace_period=60,
        )
    )

    # ---------------------------------------------------------------------
    # Outputs
    # ---------------------------------------------------------------------
    t.add_output(Output("QueryApiServiceName", Value=GetAtt(api_service, "Name")))
    t.add_output(Output("QueryWorkerServiceName", Value=GetAtt(worker_service, "Name")))

    return t


def _service_specific_env(service_cfg: dict) -> list:
    """Convert the YAML environment dict into a list of ECS Environment objects."""
    env = service_cfg.get("environment") or {}
    return [Environment(Name=k, Value=str(v)) for k, v in env.items()]


if __name__ == "__main__":
    print(build().to_yaml())
