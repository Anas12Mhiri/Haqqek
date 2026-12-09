import re
import pymupdf

# Début d'article, tolérant : "Article premier -", "Art. 21-2 :", "Art.68 -3", "Art 14. quater",
# "Art.123", "Art. 168 Les membres..." (sans séparateur)
ARTICLE_RE = re.compile(
    r"^[ \t]*\[?[ \t]*(?:Article|Art)\.?[ \t]*"
    r"(?P<num>[Pp]remier|\d+(?:[ \t]*-[ \t]*\d+)?)"
    r"(?:\.?[ \t]*(?P<suf>bis|ter|quater|quinquies|quinter|sexies|septies))?"
    r"(?=[ \t]*[-–—:.]|[ \t]+[A-ZÀ-Ý\[(]|[ \t]*$)",
    re.MULTILINE,
)

# Fin d'un article : titres de chapitre / section (le texte les place en début de ligne)
FIN_RE = re.compile(
    r"^[ \t]*\[?[ \t]*(?:CHAPITRE|TITRE|SECTION|SOUS-SECTION|LIVRE)\b.*$"
    r"|^[ \t]*\[?[ \t]*(?:Chapitre|Titre|Section|Sous-section|Livre)[ \t]+(?:[IVXLC]+|\d+|[Pp]remier|[Uu]nique)\b.*$",
    re.MULTILINE,
)


def _norm_num(num: str, suf: str | None) -> str:
    n = re.sub(r"\s*-\s*", "-", num.strip())
    return f"{n} {suf}" if suf else n


def extraire_passages(chemin: str) -> list[dict]:
    morceaux, offsets, pos = [], [], 0
    with pymupdf.open(chemin) as pdf:
        for num, page in enumerate(pdf, start=1):
            t = page.get_text("text")
            offsets.append((pos, num))
            pos += len(t) + 1
            morceaux.append(t + "\n")
    texte = "".join(morceaux)

    def page_de(p):
        n = 1
        for debut, num in offsets:
            if debut <= p: n = num
            else: break
        return n

    matches = list(ARTICLE_RE.finditer(texte))
    passages = []
    for i, m in enumerate(matches):
        fin = matches[i + 1].start() if i + 1 < len(matches) else len(texte)
        bloc = texte[m.start():fin]
        coupe = FIN_RE.search(bloc, m.end() - m.start())
        if coupe:
            bloc = bloc[:coupe.start()]
        bloc = " ".join(bloc.split())
        abroge = bloc.startswith("[")
        if abroge:
            bloc = bloc.strip("[] ")
        if len(bloc) > 20:
            passages.append({
                "abroge": abroge,
                "numero_article": _norm_num(m.group("num"), m.group("suf")),
                "page": page_de(m.start()),
                "texte": bloc,
            })
    return passages
