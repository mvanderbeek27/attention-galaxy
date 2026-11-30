"""Tokenization and stopwords for cluster keyword labels."""
from __future__ import annotations

import re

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
nbsp quot""".split()

STOPWORDS = frozenset(_EN + _ES + _DE + _FR + _PT + _IT + _JUNK)


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens (>= 3 letters, <= 20), URLs/mentions removed, stopwords dropped."""
    text = _MENTION_RE.sub(" ", _URL_RE.sub(" ", text)).lower()
    return [t for t in _TOKEN_RE.findall(text) if len(t) <= MAX_TOKEN_LEN and t not in STOPWORDS]
