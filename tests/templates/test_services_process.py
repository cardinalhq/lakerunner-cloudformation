"""Tests for services-process."""

import json

import pytest

from cardinal_cfn.children import services_process


@pytest.fixture
def td():
    return json.loads(services_process.build().to_json())


def _pubsub_sqs_env_names(td):
    """Return the set of Environment Name values on the pubsub-sqs container.

    Skips conditional entries (Fn::If with AWS::NoValue) -- only plain
    Name/Value dicts have a 'Name' key.
    """
    container = td["Resources"]["PubsubSqsTaskDef"]["Properties"]["ContainerDefinitions"][0]
    return {
        e["Name"]
        for e in container.get("Environment", [])
        if isinstance(e, dict) and "Name" in e
    }


# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------


def test_required_cross_stack_parameters(td):
    for n in (
        "InstallIdShort",
        "InstallIdLong",
        "ClusterArn",
        "TaskSecurityGroupId",
        "ExecutionRoleArn",
        "TaskRoleArn",
        "PrivateSubnetsCsv",
        "DbEndpoint",
        "DbPort",
        "DbSecretArn",
        "BucketName",
        "LicenseSecretArn",
        "MigrationComplete",
        "LakerunnerImage",
    ):
        assert n in td["Parameters"], f"missing parameter: {n}"


def test_queue_params_present_no_numbered_or_autoregister(td):
    """QueueUrl / QueueRoleArn are present (single primary queue).
    Numbered satellite queue params and autoregister params remain removed."""
    params = td.get("Parameters", {})
    assert "QueueUrl" in params, "QueueUrl must be present"
    assert "QueueRoleArn" in params, "QueueRoleArn must be present"
    # No numbered queue params (e.g. QueueUrl<n>, QueueRegion<n>).
    allowed_queue = {"QueueUrl", "QueueRoleArn"}
    numbered = [k for k in params
                if (k.startswith("QueueUrl") or k.startswith("QueueRegion") or
                    k.startswith("QueueRoleArn")) and k not in allowed_queue]
    assert not numbered, f"unexpected numbered queue param(s): {numbered}"
    # No autoregister params.
    autoregister = [k for k in params if "AutoRegister" in k or "Autoregister" in k]
    assert not autoregister, f"unexpected autoregister param(s): {autoregister}"


def test_old_pubsub_sqs_env_parameter_is_gone(td):
    """The shell-evalable PubsubSqsEnv blob is replaced by plain env vars."""
    assert "PubsubSqsEnv" not in td["Parameters"]


def test_no_alb_parameters(td):
    """services-process does not attach to the ALB and must not declare ALB inputs."""
    for n in ("HttpsListenerArn", "VpcId"):
        assert n not in td["Parameters"], f"unexpected ALB parameter present: {n}"


def test_no_storage_profile_or_api_keys_params(td):
    """The migrator seeds configdb from these SSM parameters; service tasks
    read profiles from configdb at runtime, so these are not threaded here."""
    for n in ("ApiKeysParamName", "StorageProfilesParamName"):
        assert n not in td["Parameters"], f"unexpected parameter: {n}"


def test_per_service_tunable_parameters(td):
    for n in (
        "ProcessLogsMinReplicas",
        "ProcessLogsReplicas",
        "ProcessLogsMemory",
        "ProcessMetricsMinReplicas",
        "ProcessMetricsReplicas",
        "ProcessMetricsMemory",
        "ProcessTracesMinReplicas",
        "ProcessTracesReplicas",
        "ProcessTracesMemory",
        "PubsubSqsReplicas",
    ):
        assert n in td["Parameters"], f"missing parameter: {n}"


def test_no_cpu_parameters_for_process_or_pubsub(td):
    """Per the project CLAUDE.md table: CPU is YAML-only for these services."""
    for n in (
        "ProcessLogsCpu",
        "ProcessMetricsCpu",
        "ProcessTracesCpu",
        "PubsubSqsCpu",
        "PubsubSqsMemory",
    ):
        assert n not in td["Parameters"], f"unexpected parameter: {n}"


# ---------------------------------------------------------------------------
# Core resources
# ---------------------------------------------------------------------------


PROCESS_TASK_DEFS = [
    f"Process{sig.capitalize()}{role.capitalize()}TaskDef"
    for sig, roles in services_process.PROCESS_ROLES.items()
    for role in roles
]
PROCESS_SERVICES = [t.removesuffix("TaskDef") + "Service" for t in PROCESS_TASK_DEFS]


def test_creates_one_service_per_role_plus_pubsub_and_backfill(td):
    services = [r for r in td["Resources"].values() if r["Type"] == "AWS::ECS::Service"]
    assert len(services) == 10


def test_no_target_groups(td):
    tgs = [r for r in td["Resources"].values()
           if r["Type"] == "AWS::ElasticLoadBalancingV2::TargetGroup"]
    assert len(tgs) == 0


def test_no_listener_rules(td):
    rules = [r for r in td["Resources"].values()
             if r["Type"] == "AWS::ElasticLoadBalancingV2::ListenerRule"]
    assert len(rules) == 0


def test_no_service_attaches_load_balancers(td):
    services = [r for r in td["Resources"].values() if r["Type"] == "AWS::ECS::Service"]
    for svc in services:
        lbs = svc["Properties"].get("LoadBalancers")
        assert not lbs, f"unexpected LoadBalancers on ECS service: {lbs!r}"


def test_expected_service_logical_ids_present(td):
    expected_suffixes = {
        "ProcessLogsIngestService",
        "ProcessLogsCompactService",
        "ProcessMetricsPartitionService",
        "ProcessMetricsMaterializeService",
        "ProcessMetricsCompactService",
        "ProcessMetricsRollupService",
        "ProcessTracesIngestService",
        "ProcessTracesCompactService",
        "PubsubSqsService",
        "BackfillManagerService",
    }
    found = {
        logical_id
        for logical_id, res in td["Resources"].items()
        if res["Type"] == "AWS::ECS::Service"
    }
    assert expected_suffixes <= found, f"missing services; got: {found}"


# ---------------------------------------------------------------------------
# Log groups
# ---------------------------------------------------------------------------


def test_each_service_has_unique_log_group_with_14_day_retention(td):
    log_groups = [r for r in td["Resources"].values() if r["Type"] == "AWS::Logs::LogGroup"]
    assert len(log_groups) == 10
    for lg in log_groups:
        assert lg["Properties"]["RetentionInDays"] == 14
    names = {json.dumps(lg["Properties"].get("LogGroupName")) for lg in log_groups}
    assert len(names) == 10, "log groups must have distinct names"


# ---------------------------------------------------------------------------
# IAM task roles (one per service)
# ---------------------------------------------------------------------------


def test_no_internally_managed_iam_roles(td):
    """Phase 2: all services share the customer-supplied TaskRoleArn parameter."""
    roles = [r for r in td["Resources"].values() if r["Type"] == "AWS::IAM::Role"]
    assert len(roles) == 0


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------


def test_ten_task_definitions(td):
    task_defs = [r for r in td["Resources"].values() if r["Type"] == "AWS::ECS::TaskDefinition"]
    assert len(task_defs) == 10


def test_task_definition_memory_uses_parameter_refs_for_process_services(td):
    """Process services pull Memory from CFN parameters."""
    task_defs = {
        logical_id: r
        for logical_id, r in td["Resources"].items()
        if r["Type"] == "AWS::ECS::TaskDefinition"
    }

    for logical_id in PROCESS_TASK_DEFS:
        # Every role of a signal shares that signal's memory parameter.
        expected_ref = logical_id.removesuffix("TaskDef")
        for role in ("Ingest", "Compact", "Partition", "Materialize", "Rollup"):
            expected_ref = expected_ref.removesuffix(role)
        expected_ref += "Memory"
        td_res = task_defs[logical_id]
        mem = td_res["Properties"]["Memory"]
        assert isinstance(mem, dict) and mem.get("Ref") == expected_ref, (
            f"{logical_id} Memory should be Ref({expected_ref}); got {mem!r}"
        )


def test_pubsub_sqs_task_definition_uses_yaml_defaults(td):
    """pubsub-sqs has no Cpu/Memory parameter; both come from cardinal-defaults.yaml."""
    task_defs = {
        logical_id: r
        for logical_id, r in td["Resources"].items()
        if r["Type"] == "AWS::ECS::TaskDefinition"
    }
    pubsub = task_defs["PubsubSqsTaskDef"]
    cpu = pubsub["Properties"]["Cpu"]
    mem = pubsub["Properties"]["Memory"]
    # Neither should be a Ref; both are stringified ints from YAML.
    assert not isinstance(cpu, dict), f"PubsubSqs Cpu unexpectedly templated: {cpu!r}"
    assert not isinstance(mem, dict), f"PubsubSqs Memory unexpectedly templated: {mem!r}"


def test_process_services_start_at_min_replicas(td):
    """process-* are created at Process*MinReplicas (default 1); native ECS CPU
    autoscaling scales them up to the Process*Replicas cap. Launching at the max
    would triple the steady-state Fargate footprint on every deploy."""
    services = {
        logical_id: r
        for logical_id, r in td["Resources"].items()
        if r["Type"] == "AWS::ECS::Service"
    }
    for logical_id in PROCESS_SERVICES:
        dc = services[logical_id]["Properties"]["DesiredCount"]
        min_param = _signal_prefix(logical_id) + "MinReplicas"
        assert dc == {"Ref": min_param}, f"{logical_id} DesiredCount: {dc!r}"
        assert td["Parameters"][min_param]["Default"] == "1"
        assert td["Parameters"][min_param]["MinValue"] == 1


def _signal_prefix(logical_id):
    """'ProcessMetricsMaterializeService' -> 'ProcessMetrics'."""
    for sig in ("Logs", "Metrics", "Traces"):
        if logical_id.startswith("Process" + sig):
            return "Process" + sig
    raise AssertionError(logical_id)


def test_process_services_have_cpu_scalable_target(td):
    """Each process-* service has a CPU autoscaling target spanning its
    Process*MinReplicas floor to its Process*Replicas cap, scoped to the right
    ECS service."""
    targets = {
        logical_id: r
        for logical_id, r in td["Resources"].items()
        if r["Type"] == "AWS::ApplicationAutoScaling::ScalableTarget"
    }
    expected = {
        svc.removesuffix("Service") + "ScalableTarget": (svc, _signal_prefix(svc) + "Replicas")
        for svc in PROCESS_SERVICES
    }
    assert set(targets) == set(expected), f"unexpected scalable targets: {set(targets)}"
    for logical_id, (service_id, max_param) in expected.items():
        props = targets[logical_id]["Properties"]
        assert props["ServiceNamespace"] == "ecs"
        assert props["ScalableDimension"] == "ecs:service:DesiredCount"
        assert props["MinCapacity"] == {"Ref": max_param.replace("Replicas", "MinReplicas")}
        if service_id == "ProcessMetricsMaterializeService":
            # Never more owners than partitions in the seeded layout.
            assert props["MaxCapacity"] == services_process.METRIC_PARTITIONS == 16
        else:
            assert props["MaxCapacity"] == {"Ref": max_param}
        # ResourceId points at this service via service/<cluster>/<name>.
        resource_id = props["ResourceId"]["Fn::Sub"]
        assert resource_id[0] == "service/${ClusterName}/${ServiceName}"
        assert resource_id[1]["ServiceName"] == {"Fn::GetAtt": [service_id, "Name"]}


def test_process_services_have_cpu_target_tracking_policy(td):
    """Each process-* service tracks CPU at 50%."""
    policies = {
        logical_id: r
        for logical_id, r in td["Resources"].items()
        if r["Type"] == "AWS::ApplicationAutoScaling::ScalingPolicy"
    }
    expected = {
        svc.removesuffix("Service") + "CpuScalingPolicy": svc.removesuffix("Service") + "ScalableTarget"
        for svc in PROCESS_SERVICES
    }
    assert set(policies) == set(expected), f"unexpected scaling policies: {set(policies)}"
    for logical_id, target_id in expected.items():
        props = policies[logical_id]["Properties"]
        assert props["PolicyType"] == "TargetTrackingScaling"
        assert props["ScalingTargetId"] == {"Ref": target_id}
        cfg = props["TargetTrackingScalingPolicyConfiguration"]
        assert (
            cfg["PredefinedMetricSpecification"]["PredefinedMetricType"]
            == "ECSServiceAverageCPUUtilization"
        )
        assert cfg["TargetValue"] == 50.0


def test_pubsub_sqs_has_no_autoscaling(td):
    """pubsub-sqs is a fixed-count singleton -- no scalable target or policy."""
    autoscale = [
        logical_id
        for logical_id, r in td["Resources"].items()
        if r["Type"].startswith("AWS::ApplicationAutoScaling::") and "Pubsub" in logical_id
    ]
    assert not autoscale, f"pubsub-sqs should have no autoscaling resources; got {autoscale}"


def test_pubsub_sqs_desired_count_uses_replicas_param(td):
    """pubsub-sqs has no autoscaler, so its DesiredCount is the parameter."""
    services = {
        logical_id: r
        for logical_id, r in td["Resources"].items()
        if r["Type"] == "AWS::ECS::Service"
    }
    dc = services["PubsubSqsService"]["Properties"]["DesiredCount"]
    assert isinstance(dc, dict) and dc.get("Ref") == "PubsubSqsReplicas", (
        f"PubsubSqsService DesiredCount should be Ref(PubsubSqsReplicas); got {dc!r}"
    )


def test_process_replicas_params_default_to_autoscaler_max(td):
    """Process*Replicas defaults are the autoscaler ceiling (max_replicas from
    cardinal-defaults.yaml), not the initial desired count."""
    for n in ("ProcessLogsReplicas", "ProcessMetricsReplicas", "ProcessTracesReplicas"):
        assert td["Parameters"][n]["Default"] == "10", (
            f"{n} default should be the autoscaling max; got {td['Parameters'][n]['Default']!r}"
        )


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------


def test_outputs_required(td):
    for n in [svc.removesuffix("Service") + "ServiceName" for svc in PROCESS_SERVICES] + [
        "PubsubSqsServiceName",
        "BackfillManagerServiceName",
    ]:
        assert n in td["Outputs"], f"missing output: {n}"


# ---------------------------------------------------------------------------
# Security: AssignPublicIp DISABLED + LRDB_SSLMODE require
# ---------------------------------------------------------------------------


def test_all_services_disable_public_ip(td):
    services = [r for r in td["Resources"].values() if r["Type"] == "AWS::ECS::Service"]
    for svc in services:
        awsvpc = svc["Properties"]["NetworkConfiguration"]["AwsvpcConfiguration"]
        assert awsvpc["AssignPublicIp"] == "DISABLED", (
            f"AssignPublicIp must be DISABLED; got {awsvpc['AssignPublicIp']!r}"
        )


def test_all_task_definitions_set_ssl_required(td):
    task_defs = [r for r in td["Resources"].values() if r["Type"] == "AWS::ECS::TaskDefinition"]
    for tdef in task_defs:
        for container in tdef["Properties"]["ContainerDefinitions"]:
            env = {
                e["Name"]: e["Value"]
                for e in container.get("Environment", [])
                if isinstance(e, dict) and "Name" in e
            }
            assert env.get("LRDB_SSLMODE") == "require", (
                f"{container.get('Name')} LRDB_SSLMODE must be 'require'; got {env.get('LRDB_SSLMODE')!r}"
            )


# ---------------------------------------------------------------------------
# pubsub-sqs plain SQS env vars (group 0)
# ---------------------------------------------------------------------------


def _container(td, task_def_id):
    task_def = td["Resources"][task_def_id]
    return task_def["Properties"]["ContainerDefinitions"][0]


def _env(td, task_def_id):
    container = _container(td, task_def_id)
    # Skip conditional entries (Fn::If with AWS::NoValue) -- only plain
    # Name/Value env vars have a "Name" key.
    return {
        e["Name"]: e["Value"]
        for e in container.get("Environment", [])
        if isinstance(e, dict) and "Name" in e
    }


def test_pubsub_sqs_has_sqs_env(td):
    """pubsub-sqs carries the three plain SQS_* env vars for the primary queue.
    No AUTOREGISTER or numbered SQS_*_N env vars."""
    env_names = _pubsub_sqs_env_names(td)
    for n in ("SQS_QUEUE_URL", "SQS_REGION", "SQS_ROLE_ARN"):
        assert n in env_names, f"pubsub-sqs missing {n}"
    assert "LAKERUNNER_PUBSUB_AUTOREGISTER" not in env_names
    # No numbered satellite env groups.
    assert not any(n.startswith("SQS_QUEUE_URL_") or n.startswith("SQS_REGION_") or
                   n.startswith("SQS_ROLE_ARN_") for n in env_names)


def test_no_container_command_uses_shell_wrapper(td):
    """No container wraps its command in a shell (`sh -c ... eval`): the image
    is distroless. Commands stay the plain lakerunner invocation from defaults."""
    for tdef in td["Resources"].values():
        if tdef["Type"] != "AWS::ECS::TaskDefinition":
            continue
        for container in tdef["Properties"]["ContainerDefinitions"]:
            command = container.get("Command") or []
            assert "sh" not in command, f"{container.get('Name')} command uses sh: {command!r}"
            joined = " ".join(str(c) for c in command)
            assert "sh -c" not in joined and "eval" not in joined, (
                f"{container.get('Name')} command wrapped in a shell: {command!r}"
            )


def test_process_services_have_no_sqs_env(td):
    """process-* role services never consume SQS: no SQS_* env vars."""
    for task_def_id in PROCESS_TASK_DEFS:
        env = _env(td, task_def_id)
        for n in ("SQS_QUEUE_URL", "SQS_REGION", "SQS_ROLE_ARN", "PUBSUB_SQS_ENV"):
            assert n not in env, f"{task_def_id} unexpectedly has {n}"


# ---------------------------------------------------------------------------
# pubsub-sqs: autoregister + numbered satellite env absent
# ---------------------------------------------------------------------------


def test_process_services_have_no_autoregister_env(td):
    """process-* role services must NOT carry the auto-registration env vars."""
    for task_def_id in PROCESS_TASK_DEFS:
        env = _env(td, task_def_id)
        bad = [k for k in env if "AUTOREGISTER" in k.upper()]
        assert not bad, f"{task_def_id} unexpectedly has autoregister env var(s): {bad}"


# ---------------------------------------------------------------------------
# log tracked-fields override (temporary, until a Maestro UI exists)
# ---------------------------------------------------------------------------


def test_process_logs_sets_tracked_fields_env(td):
    """process-logs carries the explicit tracked-fields override consumed by
    the log-ingest worklane (the lone GetLogTrackedFields caller)."""
    env = _env(td, "ProcessLogsIngestTaskDef")
    assert env.get("LAKERUNNER_LOG_TRACKED_FIELDS") == (
        "service_name,environment_type,installation,proc_name,partition_id"
    ), env.get("LAKERUNNER_LOG_TRACKED_FIELDS")


def test_other_process_services_have_no_tracked_fields_env(td):
    """Only the logs ingest role reads tracked fields; every other task must
    not carry the override."""
    for task_def_id in [t for t in PROCESS_TASK_DEFS if t != "ProcessLogsIngestTaskDef"] + [
        "PubsubSqsTaskDef"
    ]:
        env = _env(td, task_def_id)
        assert "LAKERUNNER_LOG_TRACKED_FIELDS" not in env, (
            f"{task_def_id} unexpectedly has LAKERUNNER_LOG_TRACKED_FIELDS"
        )


def test_process_logs_pipelines_two_slots(td):
    """process-logs overlaps I/O with a second pipeline slot; lakerunner's
    log-worker default of 1 is sequential and idles the CPU on S3/DB I/O."""
    env = _env(td, "ProcessLogsIngestTaskDef")
    assert env.get("LAKERUNNER_SCALING_PIPELINE_DEPTH") == "2"
    assert "LAKERUNNER_SCALING_WORKER_SLOTS" not in env


# ---------------------------------------------------------------------------
# One role per service (lakerunner #1966)
# ---------------------------------------------------------------------------


def test_every_process_task_names_its_role(td):
    """lakerunner >= v1.94 refuses to start a process-<signal> worker without
    LAKERUNNER_PROCESS_ROLE; each service names exactly its own role."""
    for sig, roles in services_process.PROCESS_ROLES.items():
        for role in roles:
            env = _env(td, f"Process{sig.capitalize()}{role.capitalize()}TaskDef")
            assert env["LAKERUNNER_PROCESS_ROLE"] == role
            container = _container(td, f"Process{sig.capitalize()}{role.capitalize()}TaskDef")
            assert container["Command"][-1] == f"process-{sig}"
    assert "LAKERUNNER_PROCESS_ROLE" not in _pubsub_sqs_env_names(td)


def test_materialize_pins_partition_count(td):
    """Only the materialize owner checks the layout; the other roles leave the
    variable unset (an empty value skips the check in the binary)."""
    for task_def_id in PROCESS_TASK_DEFS:
        env = _env(td, task_def_id)
        if task_def_id == "ProcessMetricsMaterializeTaskDef":
            assert env["LAKERUNNER_METRIC_PARTITIONS"] == "16"
        else:
            assert "LAKERUNNER_METRIC_PARTITIONS" not in env


# ---------------------------------------------------------------------------
# B → C boundary
# ---------------------------------------------------------------------------


def test_no_shared_resources_in_services_process(td):
    forbidden = {
        "AWS::ECS::Cluster",
        "AWS::ElasticLoadBalancingV2::LoadBalancer",
        "AWS::ElasticLoadBalancingV2::Listener",
        "AWS::SecretsManager::Secret",
        "AWS::SSM::Parameter",
        "AWS::S3::Bucket",
        "AWS::SQS::Queue",
        "AWS::SQS::QueuePolicy",
        "AWS::RDS::DBInstance",
        "AWS::RDS::DBSubnetGroup",
        "AWS::EC2::SecurityGroup",
    }
    found = {r["Type"] for r in td["Resources"].values()} & forbidden
    assert not found, f"services-process must not own shared resources; found {found}"


def _service_strategy(td, suffix):
    res = next(
        r for lid, r in td["Resources"].items()
        if r["Type"] == "AWS::ECS::Service" and lid.endswith(suffix)
    )
    return {s["CapacityProvider"] for s in res["Properties"]["CapacityProviderStrategy"]}


def _service_items(td, suffix):
    res = next(
        r for lid, r in td["Resources"].items()
        if r["Type"] == "AWS::ECS::Service" and lid.endswith(suffix)
    )
    return res["Properties"]["CapacityProviderStrategy"]


def _assert_on_demand(items):
    # Pure on-demand FARGATE for all replicas — the only deploy-reliable choice.
    assert items == [{"CapacityProvider": "FARGATE", "Weight": 1}]
    assert all("Base" not in i for i in items)


def test_pubsub_sqs_is_pure_on_demand(td):
    # pubsub-sqs is a non-autoscaled, deploy-critical singleton: pure on-demand
    # FARGATE so a rolling deploy always places. No FARGATE_SPOT.
    assert _service_strategy(td, "PubsubSqsService") == {"FARGATE"}
    _assert_on_demand(_service_items(td, "PubsubSqsService"))


def test_process_workers_are_pure_on_demand_by_default(td):
    # The shipped default (lakerunner_capacity: ondemand) disables Spot on the
    # lakerunner side, so process-* run pure on-demand FARGATE. The "fallback"
    # (spot scale-out) strategy is covered in test_services_common.py.
    for suffix in PROCESS_SERVICES:
        assert _service_strategy(td, suffix) == {"FARGATE"}, suffix
        _assert_on_demand(_service_items(td, suffix))


def test_backfill_manager_is_one_fixed_on_demand_task(td):
    res = td["Resources"]
    container = res["BackfillManagerTaskDef"]["Properties"]["ContainerDefinitions"][0]
    assert container["Command"] == ["/app/bin/lakerunner", "backfill-manager"]
    env = {e["Name"] for e in container["Environment"]}
    assert {"LRDB_HOST", "CONFIGDB_HOST", "LRDB_S3_BUCKET"} <= env
    assert not env & {"SQS_QUEUE_URL", "LAKERUNNER_PROCESS_ROLE"}
    assert res["BackfillManagerService"]["Properties"]["DesiredCount"] == 1
    assert _service_strategy(td, "BackfillManagerService") == {"FARGATE"}
    assert not [
        i for i, r in res.items()
        if r["Type"].startswith("AWS::ApplicationAutoScaling::") and "Backfill" in i
    ]
