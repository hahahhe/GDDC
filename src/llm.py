import json
from time import perf_counter

MODEL = 'qwen3.5:9b-q4_K_M'
HOST = 'http://127.0.0.1:11434'
OPTIONS = {'temperature': 0, 'num_ctx': 32768, 'num_predict': 16384}
THINK = False


def generate(prompt, schema, *, recorder, version_id, model=MODEL,
             options=None, think=THINK, chat=None):
    """One stateless Ollama call; preserve raw response even on failure."""
    options = dict(OPTIONS if options is None else options)
    json_schema = schema.model_json_schema()
    call = {'stage': 'joint_extraction', 'version_id': version_id,
            'model': model, 'host': HOST, 'options': options, 'think': think,
            'prompt': prompt, 'schema': json_schema, 'status': 'running'}
    recorder.data['llm_calls'].append(call)
    recorder.save()
    start = perf_counter()
    try:
        if chat is None:
            from ollama import Client
            chat = Client(host=HOST, timeout=1800).chat
        response = chat(model=model, messages=[{'role': 'user', 'content': prompt}],
                        format=json_schema, options=options, think=think, stream=False)
        call.update(raw_response=response.message.content,
                    input_tokens=getattr(response, 'prompt_eval_count', None),
                    output_tokens=getattr(response, 'eval_count', None),
                    done_reason=getattr(response, 'done_reason', None),
                    done=getattr(response, 'done', None))
        if call['done_reason'] == 'length' or call['done'] is False:
            raise RuntimeError('Incomplete LLM response; inspect context/output limits')
        if not call['raw_response']:
            raise ValueError('Empty LLM response')
        raw = json.loads(call['raw_response'])
        call['parsed_response'] = raw
        call['status'] = 'completed'
        return raw
    except Exception as error:
        call['status'] = 'failed'
        call['error'] = {'type': type(error).__name__, 'message': str(error)}
        raise
    finally:
        call['elapsed_sec'] = round(perf_counter() - start, 6)
        recorder.save()