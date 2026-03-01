from agent.llm.parsers import parse_input_to_spec, _fallback_parse
from agent.validation.common import validate_project_spec
import json

input_text = "project1"

print('INPUT:', input_text)
try:
    spec = _fallback_parse(input_text)
    print('FALLBACK_SPEC:', json.dumps(spec.model_dump(), default=str, ensure_ascii=False, indent=2))
    more = validate_project_spec(spec)
    print('VALIDATION:', None if more is None else json.dumps(more.model_dump(), ensure_ascii=False, indent=2))
except Exception as e:
    print('ERROR:', str(e))

try:
    spec2 = parse_input_to_spec(input_text)
    print('PARSE_SPEC:', json.dumps(spec2.model_dump(), default=str, ensure_ascii=False, indent=2))
    more2 = validate_project_spec(spec2)
    print('VALIDATION2:', None if more2 is None else json.dumps(more2.model_dump(), ensure_ascii=False, indent=2))
except Exception as e:
    print('PARSE_ERROR:', str(e))
