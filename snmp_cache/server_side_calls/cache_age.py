from cmk.server_side_calls.v1 import ActiveCheckCommand, ActiveCheckConfig, noop_parser


def _commands(params, host_config):
    yield ActiveCheckCommand(
        service_description="SNMP cache age",
        command_arguments=[str(params.get("warning", 600)), str(params.get("critical", 900)),
                           "--", host_config.name],
    )


active_check_snmp_cache_age = ActiveCheckConfig(
    name="snmp_cache_age", parameter_parser=noop_parser, commands_function=_commands,
)
