""".env·.env.ai 읽기: 줄 끝에 붙인 # 설명은 값에 들어가지 않는다."""
import os

from core import config


def test_inline_comment_is_not_part_of_the_value(tmp_path, monkeypatch):
    (tmp_path / ".env.ai").write_text(
        "STYLE_AI_GEMINI_MODEL_T=gemini-3.5-flash-lite   # 하우니·스타일\n"
        "PLAN_AI_GEMINI_MODEL_T=                         # 비우면 위와 같음\n"
        "GEMINI_API_KEY_T='ab#cd'\n", encoding="utf-8")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    for k in ("STYLE_AI_GEMINI_MODEL_T", "PLAN_AI_GEMINI_MODEL_T", "GEMINI_API_KEY_T"):
        monkeypatch.delenv(k, raising=False)
    config._load_dotenv()
    assert os.environ["STYLE_AI_GEMINI_MODEL_T"] == "gemini-3.5-flash-lite"
    assert "PLAN_AI_GEMINI_MODEL_T" not in os.environ  # 설명만 있으면 빈 값
    assert os.environ["GEMINI_API_KEY_T"] == "ab#cd"  # 공백 없이 붙은 #은 값의 일부
    for k in ("STYLE_AI_GEMINI_MODEL_T", "GEMINI_API_KEY_T"):
        os.environ.pop(k, None)
