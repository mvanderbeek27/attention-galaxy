"""Tokenization and stopwords for cluster keyword labels."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .schema import Item

_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_MENTION_RE = re.compile(r"@[\w.\-]+")
_TOKEN_RE = re.compile(r"[^\W\d_]{3,}", re.UNICODE)  # letter runs of >= 3 chars
MAX_TOKEN_LEN = 20

_EN = """the and for are but not you all any can had her was one our out has his how its may new now old see two
who did get let put say she too use that with have this will your from they know want been good much some time
very when come here just like than then them these into over also only what about would there their which could
other after first well even back still being those while where because should through before really going think
people thing things more most make made many such each does doing done dont didnt cant wont isnt its thats youre
theyre ive im lol omg yes yeah ago per via amp got him why off own same say""".split()
_ES = """que los las del por con una para como pero sus más mas muy son está esta estan este esto eso ese esa
también tambien todo todos todas cuando donde quien porque hay ser fue han han sin sobre entre desde hasta
nos les ella ellos yo tú tu mi mis nuestro solo ya aqui aquí asi así bien cada""".split()
_DE = """und der die das den dem des ein eine einen einem einer eines ist sind war nicht mit auf für von zu im
auch aber wie wenn oder bei nach aus noch nur dass schon mehr wird wurde werden kann hat haben ich du er sie es
wir ihr mir mich dir dich sich uns über mal immer sehr gibt gar ganz dann denn jetzt heute""".split()
_FR = """les des une est pas que qui dans pour sur avec vous nous mais comme tout plus sont ont être etre avoir
fait ces cette son ses leur leurs aux par très tres bien aussi sans entre même meme encore déjà deja
ils elle elles moi toi lui mon ton ma ta mes tes ce cet où donc car""".split()
_PT = """que para com uma não nao mais por como mas dos das seu sua seus suas está esta são sao foi ser tem
muito também tambem já quando mesmo ele ela eles elas nos você voce eu meu minha isso isto aqui bem só
sem sobre até entre depois ainda todo todos cada""".split()
_IT = """che non per una con sono del della dei delle più piu come anche gli questo questa quello alla alle nel
nella nei sul sulla ma ha hanno essere fatto tutto tutti molto già gia quando dove perché perche cosa mio
mia suo sua loro lui lei noi voi ancora sempre ogni""".split()
_JUNK = """don didn doesn hasn isn wasn weren ain couldn wouldn shouldn haven aren actually really
added category removed fixed updated adding link links need
http https www com org net html htm amp bsky app social jpg png gif mp4 via rt src href status
com.br edit edits page the wikipedia wiki undid revision revert reverted summary section talk
nbsp quot
morning thanks thank hello please goodnight
january february march april may june july august september october november december
jan feb mar apr jun jul aug sep sept oct nov dec""".split()

# Common meaningless CJK/Thai bigrams (particles, auxiliaries, pronouns, "is/not/have").
_CJK_STOP = """して です ます った ない これ それ ている する から まし 的な 我们 这个 一个 不是 没有 什么
ました ません いる ある なっ った れる られ こと もの ので けど から たい という ため よう さん ない
ので のに でし でした ませ しい しま して いた いて って んだ のは には では への とい への たら
だけ まで より など その この あの どの 我的 你的 他的 的是 是我 了一 在这 就是 可以 因为 所以 但是 如果 还是
已经 自己 一下 一些 这些 那个 这样 那样 我们 你们 他们 她们 的人 有点 觉得 知道 时候 现在 真的 的话
おは はよ よう うご ござ ざい いま ます おや やす すみ みな なさ さい こん んに にち ちは ばん んは
てる てい なん いう でも てた ちゃ じゃ けど だよ よね かな
ครับ ค่ะ คะ นะคะ นะครับ ที่จะ ของเรา ที่เป็น""".split()

STOPWORDS = frozenset(_EN + _ES + _DE + _FR + _PT + _IT + _JUNK)
CJK_STOPWORDS = frozenset(_CJK_STOP)

# Scripts written without spaces: Han + Hiragana + Katakana form one run class (Japanese mixes them);
# Thai is its own run. Thai combining vowels and tone marks are dropped before bigramming.
_CJK_RUN_RE = re.compile(
    "[\u3040-\u309f\u30a0-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f"
    "\U00020000-\U0002fa1f]+"
)
_THAI_RUN_RE = re.compile("[\u0e01-\u0e4e]+")
_THAI_MARKS = dict.fromkeys([0x0E31, *range(0x0E34, 0x0E3B), *range(0x0E47, 0x0E4F)])
_CJK_ANY_RE = re.compile(_CJK_RUN_RE.pattern + "|" + _THAI_RUN_RE.pattern)


def count_cjk_chars(text: str) -> int:
    """Number of Han/kana/Thai characters in text (used to judge whether a post has enough content)."""
    return sum(len(m) for m in _CJK_ANY_RE.findall(text))


def _bigrams(run: str, out: list[str]) -> None:
    for i in range(len(run) - 1):
        bg = run[i : i + 2]
        if bg not in CJK_STOPWORDS:
            out.append(bg)


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens (>= 3 letters, <= 20), URLs/mentions removed, stopwords dropped.

    Han/kana/Thai runs (no spaces between words) become character bigrams instead; Hangul is spaced, so stays words.
    """
    text = _MENTION_RE.sub(" ", _URL_RE.sub(" ", text)).lower()
    out: list[str] = []
    if text.isascii():
        return [t for t in _TOKEN_RE.findall(text) if len(t) <= MAX_TOKEN_LEN and t not in STOPWORDS]
    for run in _CJK_RUN_RE.findall(text):
        _bigrams(run, out)
    for run in _THAI_RUN_RE.findall(text):
        _bigrams(run.translate(_THAI_MARKS), out)
    rest = _THAI_RUN_RE.sub(" ", _CJK_RUN_RE.sub(" ", text))
    words = [t for t in _TOKEN_RE.findall(rest) if len(t) <= MAX_TOKEN_LEN and t not in STOPWORDS]
    return words + out


def item_terms(item: "Item") -> frozenset:
    """An item's words for anchors and labels; a Wikipedia edit counts only its article title."""
    if item.source == "wikipedia":
        title = (item.meta or {}).get("title") or item.text.split(" — ", 1)[0]
        return frozenset(tokenize(title))
    return frozenset(tokenize(item.text))


def script_of(term: str) -> str:
    """The writing system of a term's first letter, so a word is compared only with text in the same script."""
    return _script_of_char(term[0])


@lru_cache(maxsize=4096)
def _script_of_char(ch: str) -> str:
    if _CJK_RUN_RE.match(ch):
        return "CJK"
    try:
        return unicodedata.name(ch).split()[0]
    except ValueError:
        return "OTHER"
