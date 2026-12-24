"""Photos and other files attached to a request in the Assistant panel."""
import sys
from types import SimpleNamespace as NS

import pytest
from PIL import Image
from PySide6.QtCore import QMimeData, QPoint, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QImage
from PySide6.QtWidgets import QFileDialog

from meshmaster import agent, agent_api, attachments, keystore, settings
from meshmaster.attachment_strip import files_in, picture_in
from meshmaster.project import Project
from tests.test_agent_api import make, reply, text
from tests.test_agent_panel import FAKE, wait_until_done


@pytest.fixture
def panel(make_window, tmp_path):
    fake = tmp_path / "fake_claude.py"
    # "plain" is a word the files come with
    fake.write_text(FAKE.replace('"plain" in request', '"plainly" in request'))
    settings.update(assistant_command=f'"{sys.executable}" "{fake}"', assistant_notice_accepted=True)
    return make_window(Project.new()).agent_panel


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "my dog (1).JPG"
    Image.new("RGB", (3000, 2000), "tan").save(path, exif=_with_a_place())
    return path


def _with_a_place():
    exif = Image.Exif()
    exif[0x010F] = "SecretCamera"
    return exif


def urls(*paths):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    return mime


def send(qapp, panel, words=""):
    panel.box.setPlainText(words)
    panel.send()
    wait_until_done(qapp, panel)
    return panel.log.toPlainText()


# ---- what can be attached --------------------------------------------------------------------

def test_a_photo_is_copied_smaller_and_without_what_the_phone_wrote_in_it(photo, tmp_path):
    attached = attachments.attach(photo, tmp_path / "attached")
    assert attached.kind == "picture" and attached.name == "my-dog-1.jpg"
    assert max(Image.open(attached.path).size) == attachments.LONGEST_SIDE
    assert b"SecretCamera" in photo.read_bytes() and b"SecretCamera" not in attached.path.read_bytes()
    assert attachments.attach(photo, tmp_path / "attached").name == "my-dog-1-2.jpg"  # both are kept


@pytest.mark.parametrize("name, content, why", [
    ("part.stl", b"solid", "is a model"), ("photo.heic", b"x", "HEIC"), ("letter.docx", b"PK\x00\x01", "cannot be attached"),
    ("long.txt", b"a" * (attachments.MOST_TEXT + 1), "too large"), ("odd.pdf", b"hello", "not a PDF")])
def test_what_the_assistant_cannot_look_at_is_refused_in_words(name, content, why, tmp_path):
    (tmp_path / name).write_bytes(content)
    with pytest.raises(ValueError, match=why) as error:
        attachments.attach(tmp_path / name, tmp_path / "attached")
    assert name in str(error.value)


def test_only_so_many_files_go_with_one_request(photo, tmp_path):
    with pytest.raises(ValueError, match="At most"):
        attachments.attach(photo, tmp_path / "attached", waiting=attachments.MOST)


# ---- giving them to the panel ----------------------------------------------------------------

def test_the_button_attaches_and_a_click_takes_a_file_off(panel, photo, monkeypatch):
    assert panel.strip.isHidden()
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *a, **k: ([str(photo)], ""))
    panel.attach_button.click()
    assert not panel.strip.isHidden() and [a.name for a in panel.strip.files] == ["my-dog-1.jpg"]
    copy = panel.strip.files[0].path
    panel.strip.buttons[0].click()
    assert panel.strip.files == [] and panel.strip.isHidden() and not copy.exists() and photo.exists()


def test_a_picture_or_files_can_be_pasted_and_words_are_still_words(panel, photo):
    picture = QMimeData()
    image = QImage(20, 10, QImage.Format_RGB32)
    image.fill(Qt.red)
    picture.setImageData(image)
    assert panel.box.canInsertFromMimeData(picture)
    panel.box.insertFromMimeData(picture)
    panel.box.insertFromMimeData(urls(photo))
    assert [a.kind for a in panel.strip.files] == ["picture", "picture"] and panel.box.toPlainText() == ""
    cells = QMimeData()
    cells.setText("40 mm")
    cells.setImageData(image)  # as a spreadsheet does
    assert picture_in(cells) is None
    panel.box.insertFromMimeData(cells)
    assert panel.box.toPlainText() == "40 mm" and len(panel.strip.files) == 2


def test_files_can_be_dropped_and_a_dropped_model_is_left_for_the_window(panel, photo):
    def enter(widget, mime):
        event = QDragEnterEvent(QPoint(5, 5), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
        event.ignore()
        widget.dragEnterEvent(event)
        return event.isAccepted()

    model = urls("C:/x/part.stl")
    assert enter(panel, urls(photo)) and not enter(panel, model) and files_in(model) == []
    assert panel.box.canInsertFromMimeData(urls(photo)) and not panel.box.canInsertFromMimeData(model)
    assert enter(panel.window, model)


def test_a_file_that_cannot_be_attached_is_explained_and_the_others_are_kept(panel, photo, tmp_path):
    (tmp_path / "x.docx").write_bytes(b"PK\x00")
    panel.strip.add([tmp_path / "x.docx", tmp_path / "gone.txt", photo])
    said = panel.log.toPlainText()
    assert "x.docx cannot be attached" in said and "gone.txt" in said and len(panel.strip.files) == 1


# ---- sending them ----------------------------------------------------------------------------

def test_claude_code_is_told_where_the_files_are_and_may_read_them(panel, photo, qapp):
    panel.strip.add([photo])
    copy = panel.strip.files[0].path
    said = send(qapp, panel, "make this dog")
    assert "You: make this dog (attached: my-dog-1.jpg)" in said and copy.as_posix() in said
    assert panel._pictures in copy.parents and copy.exists()  # the folder it may read, there for a follow-up
    assert panel.strip.files == [] and panel.strip.isHidden()
    assert send(qapp, panel, "bigger").count("(attached:") == 1


def test_files_can_go_without_words(panel, photo, qapp):
    panel.strip.add([photo])
    said = send(qapp, panel)
    assert "You: (attached: my-dog-1.jpg)" in said and "Make a model of what the attached files show" in said


def test_files_wait_again_when_the_request_never_got_through(panel, photo, qapp):
    panel.strip.add([photo])
    send(qapp, panel, "crash")
    assert [a.name for a in panel.strip.files] == ["my-dog-1.jpg"]


def test_files_are_not_sent_twice_when_a_limit_ended_the_request(panel, photo):
    panel.strip.add([photo])
    panel._files_sent = panel.strip.take()
    line = '{"type": "result", "subtype": "error_max_turns", "is_error": true, "session_id": "s"}'
    [event] = agent.parse_line(line)
    panel._deliver(event)
    panel._files_not_seen()  # the program then ends with an error too
    assert panel.strip.files == [] and panel.session_id == "s"


def test_a_script_can_put_an_attached_photo_on_a_plane_but_reach_nothing_else(panel, photo, qapp):
    panel.strip.add([photo])
    folder = panel.strip.folder
    (folder.parent / "private.jpg").write_bytes(photo.read_bytes())
    send(qapp, panel, "hello")
    project = panel.window.project  # not saved, so its scripts have no folder of their own
    project.run_source('project.add_photo("attached/my-dog-1.jpg", height=50)')
    assert project.planes[0].photo is not None
    for path in ("attached/../private.jpg", "attached/none.jpg", (folder.parent / "private.jpg").as_posix()):
        with pytest.raises(Exception, match="folder"):
            project.run_source(f'project.add_photo("{path}")')
    with pytest.raises(Exception, match="folder"):
        project.run_source('project.save("attached/my-dog-1.jpg")')


# ---- through the API -------------------------------------------------------------------------

def test_through_the_api_the_files_go_with_the_request(photo, tmp_path):
    (tmp_path / "sizes.csv").write_text("leg,40", encoding="utf-8")
    (tmp_path / "plan.pdf").write_bytes(b"%PDF-1.4 x")
    attached = [attachments.attach(p, tmp_path / "attached") for p in (photo, tmp_path / "sizes.csv", tmp_path / "plan.pdf")]
    model, client, events = make(Project.new(), tmp_path, *[reply(text("ok"), stop="end_turn")] * 2)
    model.ask("make it", events.append, attached=attached)
    content = client.asked[0]["messages"][0]["content"]
    assert [p["type"] for p in content] == ["text", "image", "document", "document", "text"]
    assert content[1]["source"]["media_type"] == "image/jpeg" and content[2]["source"]["data"] == "leg,40"
    assert content[-1]["text"] == "make it"
    model.ask("and this", events.append, attached=attached[:1])
    marked = [p for m in client.asked[1]["messages"] if m["role"] == "user" for p in m["content"] if "cache_control" in p]
    assert len(marked) == 1  # the service allows four in all


def test_a_request_the_service_refuses_is_not_left_in_the_conversation(photo, tmp_path):
    model, client, events = make(Project.new(), tmp_path, reply(text("ok"), stop="end_turn"))
    working, client.create = client.create, lambda **given: 1 / 0
    model.ask("x", events.append, attached=[attachments.attach(photo, tmp_path / "attached")])
    assert events[-1].kind == "failed" and not events[-1].kept and model.messages == []
    client.create = working
    model.ask("again", events.append)
    assert len(client.asked[0]["messages"]) == 1 and events[-1].kind == "done"


def test_the_panel_sends_files_through_the_api(panel, photo, qapp, monkeypatch):
    settings.update(assistant_backend="api")
    monkeypatch.setattr(keystore, "get_api_key", lambda: "key")
    asked = []

    def create(**given):
        asked.append(list(given["messages"]))
        return NS(content=[NS(type="text", text="Done.")], stop_reason="end_turn", usage=NS(input_tokens=1, output_tokens=1))

    panel.client_factory = lambda key: NS(messages=NS(create=create))
    panel.strip.add([photo])
    send(qapp, panel, "make this dog")
    content = asked[0][0]["content"]
    assert content[1]["type"] == "image" and "my-dog-1.jpg (picture)" in content[-1]["text"]
    assert str(panel._pictures.as_posix()) not in content[-1]["text"]


def test_many_files_scroll_instead_of_widening_the_panel(panel, photo, qapp):
    panel.window.show()
    panel.window.agent_dock.show()
    panel.strip.add([photo])
    qapp.processEvents()
    one, width = panel.strip.height(), panel.minimumSizeHint().width()
    panel.strip.add([photo] * 9)
    panel.strip.resize(400, panel.strip.height())
    assert panel.strip.height() > one and panel.minimumSizeHint().width() == width
