"""POST /funnyfy with a fake LLM server injected."""
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_chat_client
from app.llm.funnyfy import TOOL, ProposeRewrite
from app.main import app
from tests.fakes import FakeChatClient, TimeoutChatClient, message, tool_call

GOOD = {"rewritten_text": "My code compiled. I am now legally a wizard.", "style": "absurd"}


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


def use(fake):
    app.dependency_overrides[get_chat_client] = lambda: fake
    return fake


def test_tool_parameters_come_from_the_pydantic_schema():
    assert TOOL["function"]["name"] == "propose_rewrite"
    assert TOOL["function"]["parameters"] == ProposeRewrite.model_json_schema()
    assert set(TOOL["function"]["parameters"]["properties"]) == {"rewritten_text", "style"}


def test_success(client):
    fake = use(FakeChatClient(tool_call(GOOD)))
    response = client.post("/funnyfy", json={"text": "My code compiled."})
    assert response.status_code == 200
    assert response.json() == {"original": "My code compiled.", "rewritten": GOOD["rewritten_text"],
                               "style": "absurd", "model": "fake-model"}
    assert fake.payloads[0]["tools"] == [TOOL]
    assert fake.payloads[0]["messages"][-1] == {"role": "user", "content": "My code compiled."}


def test_retry_once_then_success(client):
    fake = use(FakeChatClient(message("Haha, here is a funnier one!"), tool_call(GOOD)))
    assert client.post("/funnyfy", json={"text": "hi"}).status_code == 200
    assert len(fake.payloads) == 2


def test_timeout_gives_503(client):
    use(TimeoutChatClient())
    response = client.post("/funnyfy", json={"text": "hi"})
    assert response.status_code == 503
    assert "Traceback" not in response.text


def test_plain_text_answer_gives_502(client):
    fake = use(FakeChatClient(message("Sure! Funnier: hi hi"), message("hi hi hi")))
    response = client.post("/funnyfy", json={"text": "hi"})
    assert response.status_code == 502
    assert len(fake.payloads) == 2, "exactly one retry"
    assert "Traceback" not in response.text


@pytest.mark.parametrize("bad", [
    {"rewritten_text": "", "style": "pun"},
    {"rewritten_text": "x" * 501, "style": "pun"},
    {"rewritten_text": "ok", "style": "banana"},
    {"style": "pun"},
    "{not json",
])
def test_invalid_arguments_give_502(client, bad):
    use(FakeChatClient(tool_call(bad), tool_call(bad)))
    assert client.post("/funnyfy", json={"text": "hi"}).status_code == 502


def test_other_tool_gives_502(client):
    use(FakeChatClient(tool_call(GOOD, name="delete_post"), tool_call(GOOD, name="delete_post")))
    assert client.post("/funnyfy", json={"text": "hi"}).status_code == 502


@pytest.mark.parametrize("body", [{"text": ""}, {"text": "   "}, {"text": "x" * 501}, {}])
def test_invalid_input_gives_422(client, body):
    fake = use(FakeChatClient())
    assert client.post("/funnyfy", json=body).status_code == 422
    assert fake.payloads == [], "the model is not called"
