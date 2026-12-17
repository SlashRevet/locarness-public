from locarness.llm import parse_json, split_reasoning


def test_split_inline_thinking():
    assert split_reasoning("<think>hmm</think>\n{\"a\": 1}") == ('{"a": 1}', "hmm")
    assert split_reasoning('{"a": 1}') == ('{"a": 1}', "")


def test_parse_json_tolerates_a_fence():
    assert parse_json('```json\n{"a": 1}\n```') == ({"a": 1}, None)
    data, err = parse_json("{oops")
    assert data is None and err


def _capture(thinking, effort=None):
    import json

    import httpx

    from locarness.llm import OpenAICompatModel

    sent = {}

    def handler(request):
        sent.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}], "usage": {}})

    m = OpenAICompatModel("m", thinking=thinking, effort=effort, http=httpx.Client(transport=httpx.MockTransport(handler)))
    m.complete([{"role": "user", "content": "x"}], {"type": "object"})
    return sent


def test_thinking_off_sends_the_switch_lm_studio_honours():
    body = _capture(False)
    assert body["reasoning_effort"] == "none"
    assert body["chat_template_kwargs"] == {"enable_thinking": False}


def test_thinking_default_sends_no_switch():
    body = _capture(None)
    assert "reasoning_effort" not in body and "chat_template_kwargs" not in body


def test_an_effort_reaches_the_template_only_with_thinking_on():
    """D-097 (R-232): the effort goes to the chat template's `reasoning_effort`, never as a top-level graded value (LM
    Studio maps that to "on", lmstudio-bug-tracker #2284); with thinking off or unset the body is as before."""
    on = _capture(True, "low")
    assert on["chat_template_kwargs"] == {"enable_thinking": True, "reasoning_effort": "low"} and "reasoning_effort" not in on, (
        "D-097: with thinking on, the effort reaches the template's variable only")
    assert _capture(False, "low") == _capture(False) and _capture(None, "low") == _capture(None), (
        "D-097: without thinking on the effort changes nothing")



def test_a_sampling_sends_every_field_and_none_sends_the_temperature_alone():
    """D-200 (R-626): llama-server filled the unsent fields with the GGUF's top_k 20, LM Studio with its own values."""
    import json

    import httpx

    from locarness.llm import OpenAICompatModel, Sampling

    sent = []
    http = httpx.Client(transport=httpx.MockTransport(lambda r: (sent.append(json.loads(r.content)), httpx.Response(
        200, json={"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}], "usage": {}}))[1]))
    m = OpenAICompatModel("m", http=http)
    m.complete([{"role": "user", "content": "x"}], {"type": "object"}, temperature=0.3, sampling=Sampling(top_k=40))
    m.complete([{"role": "user", "content": "x"}], {"type": "object"}, temperature=0.3)
    assert {k: sent[0][k] for k in Sampling().fields()} == {"temperature": 0.3, "top_k": 40, "top_p": 0.95, "min_p": 0.05,
                                                           "repeat_penalty": 1.0, "presence_penalty": 0.0}, (
        f"SAMPLING-body: every field of the sampling is in the request: {sent[0]}")
    assert "top_k" not in sent[1] and sent[1]["temperature"] == 0.3, "without a sampling the request is as before (dark)"
