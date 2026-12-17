"""Profile pictures: upload validation and the descriptor that travels."""
import base64

import pytest

from learnloop.config import Settings
from learnloop.web import avatar as av
from learnloop.web.db import Database

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
GIF_1PX = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")
JPEG_HEAD = b"\xff\xd8\xff\xe0" + b"\x00" * 40
WEBP_HEAD = b"RIFF" + b"\x24\x00\x00\x00" + b"WEBP" + b"VP8 " + b"\x00" * 24


def _data_url(raw: bytes, declared: str = "image/png") -> str:
    return f"data:{declared};base64," + base64.b64encode(raw).decode()


@pytest.mark.parametrize("raw, expected", [
    (PNG_1PX, "png"), (GIF_1PX, "gif"), (JPEG_HEAD, "jpg"), (WEBP_HEAD, "webp"),
])
def test_format_comes_from_the_bytes_not_the_label(raw, expected):
    """The declared MIME type is the browser's word for it, the magic number is"""
    _, ext = av.decode_data_url(_data_url(raw, declared="image/jpeg"))
    assert ext == expected


def test_round_trips_the_actual_bytes():
    raw, ext = av.decode_data_url(_data_url(PNG_1PX))
    assert raw == PNG_1PX and ext == "png"


def test_rejects_a_non_image_with_an_image_label():
    with pytest.raises(av.AvatarError, match="not a PNG"):
        av.decode_data_url(_data_url(b"<?php echo 'hi'; ?>"))


def test_rejects_anything_that_is_not_a_data_url():
    for bad in ("", "https://example.com/cat.png", "data:text/plain;base64,aGk=", "not a url"):
        with pytest.raises(av.AvatarError):
            av.decode_data_url(bad)


def test_rejects_undecodable_base64():
    with pytest.raises(av.AvatarError, match="could not be decoded"):
        av.decode_data_url("data:image/png;base64,!!!not base64!!!")


def test_enforces_the_size_cap_before_sniffing():
    """Size is checked on the decoded bytes, so a valid-but-huge PNG is refused"""
    huge = PNG_1PX + b"\x00" * (av.MAX_BYTES + 1)
    with pytest.raises(av.AvatarError, match="KB"):
        av.decode_data_url(_data_url(huge))


@pytest.mark.parametrize("learner_id", [
    "../../etc/passwd", "..\\..\\windows\\system32", "/etc/shadow", "..", ".",
    "user_1/../../x", "con", "a" * 500, "", "user 1; rm -rf /",
])
def test_a_learner_id_cannot_escape_the_avatars_directory(tmp_path, learner_id):
    """The id reaches the filesystem, so traversal has to die at the name."""
    path = av.photo_path(tmp_path, learner_id, "png")
    resolved = path.resolve()
    assert resolved.parent == (tmp_path / "avatars").resolve()
    assert len(path.name) <= 84


def test_a_new_upload_replaces_an_earlier_one_in_another_format(tmp_path):
    """Otherwise switching PNG -> GIF leaves the old file behind, and which one"""
    av.save_photo(tmp_path, "user_1", PNG_1PX, "png")
    assert av.photo_path(tmp_path, "user_1", "png").exists()
    av.save_photo(tmp_path, "user_1", GIF_1PX, "gif")
    assert av.photo_path(tmp_path, "user_1", "gif").exists()
    assert not av.photo_path(tmp_path, "user_1", "png").exists()


@pytest.fixture()
def db(tmp_path):
    return Database(Settings(data_dir=tmp_path, database_url=f"sqlite:///{tmp_path/'t.db'}"))


def test_no_choice_means_no_descriptor(db):
    """None is a real answer, not a missing one: the browser draws the creature"""
    with db.session() as s:
        assert db.avatar_public(s, "user_1") is None


def test_a_chosen_creature_travels_as_an_index(db):
    with db.session() as s:
        db.set_avatar(s, "user_1", kind="animal", style=7)
        assert db.avatar_public(s, "user_1") == {"kind": "animal", "style": 7}


def test_a_photo_travels_as_a_version_not_as_bytes(db):
    """What the group snapshot carries has to stay tiny: it is re-sent on every"""
    with db.session() as s:
        db.set_avatar(s, "user_1", kind="photo", ext="png")
        desc = db.avatar_public(s, "user_1")
    assert desc == {"kind": "photo", "v": 1}
    assert len(str(desc)) < 60


def test_each_upload_bumps_the_version_so_caches_cannot_win(db):
    with db.session() as s:
        first = db.set_avatar(s, "user_1", kind="photo", ext="png").version
        second = db.set_avatar(s, "user_1", kind="photo", ext="png").version
    assert second == first + 1


def test_switching_back_to_a_creature_remembers_the_earlier_pick(db):
    with db.session() as s:
        db.set_avatar(s, "user_1", kind="animal", style=4)
        db.set_avatar(s, "user_1", kind="photo", ext="png")
        db.set_avatar(s, "user_1", kind="animal")
        assert db.avatar_public(s, "user_1") == {"kind": "animal", "style": 4}


def test_a_whole_member_list_resolves_in_one_query(db):
    """How a group snapshot is enriched: members without a picture are simply"""
    with db.session() as s:
        db.set_avatar(s, "user_1", kind="animal", style=2)
        db.set_avatar(s, "user_2", kind="photo", ext="jpg")
        got = db.avatars_for(s, ["user_1", "user_2", "user_3", ""])
    assert got == {"user_1": {"kind": "animal", "style": 2},
                   "user_2": {"kind": "photo", "v": 1}}


def test_the_same_learner_looks_the_same_to_every_reader(db):
    """The point of the feature: the picture is a property of the account, not"""
    with db.session() as first_session:
        db.set_avatar(first_session, "user_9", kind="animal", style=11)
    with db.session() as other_machine:
        assert db.avatar_public(other_machine, "user_9") == {"kind": "animal", "style": 11}
