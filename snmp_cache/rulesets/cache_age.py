from cmk.rulesets.v1 import Help, Message, Title
from cmk.rulesets.v1.form_specs import DefaultValue, DictElement, Dictionary, Integer, validators
from cmk.rulesets.v1.rule_specs import ActiveCheck, Topic


def _thresholds(values):
    if values["warning"] >= values["critical"]:
        raise validators.ValidationError(Message("The warning threshold must be below the critical threshold."))


def _seconds(title, default, upper):
    return DictElement(required=True, parameter_form=Integer(
        title=Title(title),
        prefill=DefaultValue(default),
        custom_validate=(validators.NumberInRange(min_value=1, max_value=upper),),
    ))


def _form():
    return Dictionary(
        help_text=Help("Measures the age of the last complete stored SNMP walk. "
                       "The cache collector withdraws managed walks older than 900 seconds."),
        custom_validate=(_thresholds,),
        elements={
            "warning": _seconds("Warning at age (seconds)", 600, 899),
            "critical": _seconds("Critical at age (seconds)", 900, 900),
        },
    )


rule_spec_snmp_cache_age = ActiveCheck(
    name="snmp_cache_age",
    title=Title("SNMP cache age"),
    parameter_form=_form,
    topic=Topic.NETWORKING,
)
