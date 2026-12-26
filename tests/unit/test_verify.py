from app.modules.ai.tools import verify


def test_quotes_must_be_in_the_book():
    passages = ["First.", "He said:\n“Do not wait; the time will\nnever be just right.” Then he left."]
    found = verify.find_quote("do not wait, the time will never be “just right”", passages)
    assert found == (1, "Do not wait; the time will never be just right.")
    for wrong in ("the time will always be right", "", "...", "o not wait"):
        assert verify.find_quote(wrong, passages) is None


def test_made_up_quotes_lose_their_marks():
    text = verify.fix_quotes('She said "do not Wait," and "go home".', ["Do not wait."])
    assert text == "She said “Do not wait,” and go home."


def test_sentences_join_to_the_same_text():
    text = "One. Two!  “Three?” Four\n\nFive 3.5 six."
    assert "".join(verify.sentences(text)) == text
    assert len(verify.sentences(text)) == 5
