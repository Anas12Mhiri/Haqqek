import re
import pymupdf

# Début d'article, tolérant : "Article premier -", "Art. 21-2 :", "Art.68 -3", "Art 14. quater",
# "Art.123", "Art. 168 Les membres..." (sans séparateur), "Article\npremier.-" (coupé sur 2 lignes),
# "Articles 10 et 11 (Abrogés...)", "Articles 110 à 113 (...)", "Articles 2, 3 et 4 (...)" (groupes)
ARTICLE_RE = re.compile(
    r"^[ \t]*\[?[ \t]*(?:Articles?|Art)\.?[ \t]*\n?[ \t]*"
    r"(?P<num>[Pp]remier|\d+(?:[ \t]*-[ \t]*\d+)?)"
    r"(?:\.?[ \t]*(?P<suf>bis|ter|quater|quinquies|quinter|sexies|septies))?"
    r"(?P<groupe>(?:[ \t]*(?:,|et|à)[ \t]*\d+)+)?"
    r"(?:\(\*+\))?"  # renvoi à une note : "Article 822(*).-"
    r"(?=[ \t]*[-–—:.]|[ \t]+[A-ZÀ-Ý\[(]|[ \t]*$)",
    re.MULTILINE,
)

# Article abrogé sans crochets : "Article 405 (Abrogé par la loi ...)", "Art. 5 - (Abrogés ...)"
ABROGE_RE = re.compile(r"[\s.\-–—:]*\(\s*[Aa]brog[ée]")

# En-têtes et pieds de page répétés à chaque page (sinon ils se retrouvent au milieu des articles) :
# "Imprimerie Officielle de la République Tunisienne" + numéro de page (codes de l'IORT),
# "N° 74" / "Journal Officiel de la République Tunisienne — ..." / "Page 1979" (JORT)
ENTETE_RE = re.compile(
    r"^[ \t]*(?:Imp\w*erie Officielle de la République Tunisienne[ \t]*\d*(?:[ \t]*\n[ \t]*\d+)?"
    r"|N°[ \t]*\d+|Journal Officiel de la République Tunisienne[ \t]*[—–-].*|Page[ \t]+\d+)[ \t]*$",
    re.MULTILINE,
)

# Article d'une autre loi recopié dans le texte qui le modifie : "Art. 33 (nouveau) : ..." (lois de
# finances). Ce n'est pas un article du texte : il reste dans l'article qui le contient.
NOUVEAU_RE = re.compile(r"[ \t]*\(\s*(?:\w+\s+)?nouveau\s*\)", re.IGNORECASE)  # "(nouveau)", "(bis nouveau)"

# Loi de promulgation placée avant le code ("Article premier - Les textes ci-après sont promulgués...") :
# si un nouvel "Article premier" arrive après au plus ce nombre d'articles, ceux-ci sont écartés.
MAX_ARTICLES_PROMULGATION = 10

# Fin d'un article : titres de chapitre / section (le texte les place en début de ligne)
FIN_RE = re.compile(
    r"^[ \t]*\[?[ \t]*(?:CHAPITRE|TITRE|SECTION|SOUS-SECTION|LIVRE)\b.*$"
    r"|^[ \t]*\[?[ \t]*(?:Chapitre|Titre|Section|Sous-section|Livre)[ \t]+(?:[IVXLC]+|\d+|[Pp]remier|[Uu]nique)\b.*$",
    re.MULTILINE,
)


def _norm_num(num: str, suf: str | None, groupe: str | None = None) -> str:
    n = re.sub(r"\s*-\s*", "-", num.strip())
    if n.lower() == "premier":  # "Article Premier" -> "premier" (comme dans le reste du corpus)
        n = "premier"
    if suf:
        n = f"{n} {suf}"
    if groupe:  # "10 et 11", "110 à 113", "2, 3 et 4"
        n += re.sub(r"\s*,\s*", ", ", re.sub(r"\s+", " ", groupe)).rstrip()
    return n


def extraire_passages(chemin: str) -> list[dict]:
    morceaux, offsets, pos = [], [], 0
    with pymupdf.open(chemin) as pdf:
        for num, page in enumerate(pdf, start=1):
            t = ENTETE_RE.sub("", page.get_text("text"))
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

    matches = [m for m in ARTICLE_RE.finditer(texte) if not NOUVEAU_RE.match(texte, m.end())]
    passages = []
    for i, m in enumerate(matches):
        fin = matches[i + 1].start() if i + 1 < len(matches) else len(texte)
        bloc = texte[m.start():fin]
        coupe = FIN_RE.search(bloc, m.end() - m.start())
        if coupe:
            bloc = bloc[:coupe.start()]
        # abrogé : entre crochets (Code du travail) ou "(Abrogé ...)" juste après le numéro
        abroge = bloc.lstrip().startswith("[") or bool(ABROGE_RE.match(bloc, m.end() - m.start()))
        bloc = " ".join(bloc.split())
        if bloc.startswith("["):
            bloc = bloc.strip("[] ")
        if m.group("num").lower() == "premier" and 0 < len(passages) <= MAX_ARTICLES_PROMULGATION:
            passages = []  # ce qui précède était la loi de promulgation, pas le texte lui-même
        if len(bloc) > 20:
            passages.append({
                "abroge": abroge,
                "numero_article": _norm_num(m.group("num"), m.group("suf"), m.group("groupe")),
                "page": page_de(m.start()),
                "texte": bloc,
            })
    return passages
