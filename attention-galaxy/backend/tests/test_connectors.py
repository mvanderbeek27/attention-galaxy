from galaxy.connectors.jetstream import parse_message
from galaxy.connectors.wikimedia import parse_event

DID = "did:plc:abc"


def commit(record=None, op="create", rkey="3kxyz"):
    c = {"rev": "r", "operation": op, "collection": "app.bsky.feed.post", "rkey": rkey}
    if record is not None:
        c["record"] = record
    return {"did": DID, "time_us": 1764512345123000, "kind": "commit", "commit": c}


def test_post_with_text():
    it = parse_message(commit({"text": "hello world", "langs": ["en", "de"]}), ts_ingest=1764512345.456)
    assert it.id == f"bsky:at://{DID}/app.bsky.feed.post/3kxyz"
    assert it.source == "bluesky" and it.kind == "post"
    assert it.ts_event == 1764512345.123 and it.ts_ingest == 1764512345.456
    assert it.text == "hello world" and it.lang == "en"
    assert it.url == f"https://bsky.app/profile/{DID}/post/3kxyz"


def test_external_embed_title():
    rec = {"text": "look", "embed": {"$type": "app.bsky.embed.external",
                                      "external": {"title": "Big News", "uri": "http://x"}}}
    assert parse_message(commit(rec)).text == "look\nBig News"


def test_image_alt_and_record_with_media():
    rec = {"text": "pic", "embed": {"$type": "app.bsky.embed.images",
                                    "images": [{"alt": "a cat"}, {"alt": ""}, {"alt": "a dog"}]}}
    assert parse_message(commit(rec)).text == "pic\na cat\na dog"
    rec = {"text": "", "embed": {"$type": "app.bsky.embed.recordWithMedia",
                                 "record": {"record": {"uri": "at://x"}},
                                 "media": {"$type": "app.bsky.embed.images", "images": [{"alt": "sunset"}]}}}
    assert parse_message(commit(rec)).text == "sunset"


def test_empty_text_dropped():
    assert parse_message(commit({"text": "   "})) is None


def test_adult_label_dropped():
    rec = {"text": "nsfw", "labels": {"$type": "com.atproto.label.defs#selfLabels",
                                      "values": [{"val": "porn"}]}}
    assert parse_message(commit(rec)) is None
    rec["labels"]["values"] = [{"val": "something-else"}]
    assert parse_message(commit(rec)) is not None


def test_delete_and_non_commit():
    it = parse_message(commit(op="delete"))
    assert it.kind == "delete" and it.text == "" and it.id.endswith("/3kxyz")
    assert parse_message({"did": DID, "kind": "identity", "time_us": 1}) is None
    assert parse_message(commit({"text": "x"}, op="update")) is None


def wiki_event(**kw):
    ev = {"id": 1834567890, "type": "edit", "namespace": 0, "title": "Tsunami", "comment": "fix typo",
          "timestamp": 1764512345, "bot": False, "wiki": "enwiki", "server_name": "en.wikipedia.org",
          "meta": {"uri": "https://en.wikipedia.org/wiki/Tsunami", "domain": "en.wikipedia.org"}}
    ev.update(kw)
    return ev


def test_wiki_edit_kept():
    it = parse_event(wiki_event(), ts_ingest=1764512346.0)
    assert it.id == "wiki:enwiki:1834567890"
    assert it.source == "wikipedia" and it.kind == "edit"
    assert it.text == "Tsunami — fix typo" and it.lang == "en"
    assert it.url == "https://en.wikipedia.org/wiki/Tsunami"
    assert it.meta == {"wiki": "enwiki", "title": "Tsunami", "bot": False}


def test_wiki_no_comment_and_wikidata_lang():
    it = parse_event(wiki_event(comment="", server_name="species.wikimedia.org", wiki="specieswiki"))
    assert it.text == "Tsunami" and it.lang is None


def test_wiki_filters():
    assert parse_event(wiki_event(bot=True)) is None
    assert parse_event(wiki_event(type="categorize")) is None
    assert parse_event(wiki_event(type="log")) is None
    assert parse_event(wiki_event(namespace=1)) is None
    assert parse_event(wiki_event(meta={"domain": "canary", "uri": "x"})) is None
    assert parse_event(wiki_event(type="new")).kind == "new"


def test_wikidata_commons_excluded():
    assert parse_event(wiki_event(wiki="wikidatawiki", server_name="www.wikidata.org")) is None
    assert parse_event(wiki_event(wiki="commonswiki", server_name="commons.wikimedia.org")) is None


def test_links_from_facets_and_card():
    rec = {
        "text": "look at this",
        "facets": [{"features": [{"$type": "app.bsky.richtext.facet#link", "uri": "https://a.example/x"},
                                 {"$type": "app.bsky.richtext.facet#tag", "tag": "news"}]}],
        "embed": {"external": {"uri": "https://b.example/y", "title": "Big News"}},
    }
    assert parse_message(commit(rec)).meta == {"links": ["https://a.example/x", "https://b.example/y"]}
    assert parse_message(commit({"text": "no links here at all"})).meta == {}
