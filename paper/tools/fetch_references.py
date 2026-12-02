"""Build paper/references.json (CSL-JSON) from DOIs (doi.org content negotiation).

Titles/containers come from the verified list in docs/fuentes/verificacion_datasets_referencias.md
(sentence case, as APA 7 requires); authors, dates, volume/issue/pages come from the registry
metadata. Items without a usable DOI record (laws, WHO, UNESCO, conference papers whose DOI is
an arXiv DOI, DataCite datasets) are built by hand. TLS is always verified with certifi.

Run: python paper/tools/fetch_references.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import certifi
import requests

OUT = Path(__file__).resolve().parents[1] / "references.json"
UA = "reference-builder/1.0 (academic coursework)"

# id -> (doi, title override or None). Fetched from the registry.
FETCH: dict[str, tuple[str, str | None]] = {
    "strack2014": ("10.1155/2014/781670", "Impact of HbA1c measurement on hospital readmission rates: Analysis of 70,000 clinical database patient records"),
    "kansagara2011": ("10.1001/jama.2011.1515", "Risk prediction models for hospital readmission: A systematic review"),
    "huang2021": ("10.1186/s12874-021-01284-z", "Application of machine learning in predicting hospital readmissions: A scoping review of the literature"),
    "obermeyer2019": ("10.1126/science.aax2342", "Dissecting racial bias in an algorithm used to manage the health of populations"),
    "rajkomar2018": ("10.7326/M18-1990", "Ensuring fairness in machine learning to advance health equity"),
    "chen2021": ("10.1146/annurev-biodatasci-092820-114757", "Ethical machine learning in healthcare"),
    "chen2023": ("10.1038/s41551-023-01056-8", "Algorithmic fairness in artificial intelligence for medicine and healthcare"),
    "gianfrancesco2018": ("10.1001/jamainternmed.2018.3763", "Potential biases in machine learning algorithms using electronic health record data"),
    "vyas2020": ("10.1056/NEJMms2004740", "Hidden in plain sight: Reconsidering the use of race correction in clinical algorithms"),
    "pfohl2021": ("10.1016/j.jbi.2020.103621", "An empirical characterization of fair machine learning for clinical risk prediction"),
    "kamiran2012": ("10.1007/s10115-011-0463-8", "Data preprocessing techniques for classification without discrimination"),
    "lundberg2020": ("10.1038/s42256-019-0138-9", "From local explanations to global understanding with explainable AI for trees"),
    "ghassemi2021": ("10.1016/S2589-7500(21)00208-9", "The false hope of current approaches to explainable artificial intelligence in health care"),
    "mehrabi2021": ("10.1145/3457607", "A survey on bias and fairness in machine learning"),
    "chouldechova2017": ("10.1089/big.2016.0047", "Fair prediction with disparate impact: A study of bias in recidivism prediction instruments"),
    "raza2022": ("10.1016/j.health.2022.100100", "A machine learning model for predicting, diagnosing, and mitigating health disparities in hospital readmission"),
    "mateedulsatit2026": ("10.2196/102146", "Detecting and mitigating AI bias in health care: Development and validation of a unified multistage framework"),
    "sweeney2002": ("10.1142/S0218488502001648", "k-Anonymity: A model for protecting privacy"),
    "rocher2019": ("10.1038/s41467-019-10933-3", "Estimating the success of re-identifications in incomplete datasets using generative models"),
    "goddard2012": ("10.1136/amiajnl-2011-000089", "Automation bias: A systematic review of frequency, effect mediators, and mitigators"),
    "char2018": ("10.1056/NEJMp1714229", "Implementing machine learning in health care: Addressing ethical challenges"),
    "barocas2016": ("10.15779/Z38BG31", "Big data's disparate impact"),
    "jobin2019": ("10.1038/s42256-019-0088-2", "The global landscape of AI ethics guidelines"),
    "floridi2018": ("10.1007/s11023-018-9482-5", "AI4People: An ethical framework for a good AI society: Opportunities, risks, principles, and recommendations"),
    "mittelstadt2019": ("10.1038/s42256-019-0114-4", "Principles alone cannot guarantee ethical AI"),
    "ncdrisc2024": ("10.1016/S0140-6736(24)02317-1", "Worldwide trends in diabetes prevalence and treatment from 1990 to 2022: A pooled analysis of 1108 population-representative studies with 141 million participants"),
    "barcenas2025": ("10.26422/ripi.2025.2200.bar", "Sesgos en la inteligencia artificial en el sector salud: Una revisión sistemática en el contexto iberoamericano"),
    "mokander2021": ("10.1007/s11948-021-00319-4", "Ethics-based auditing of automated decision-making systems: Nature, scope, and limitations"),
    "collins2024": ("10.1136/bmj-2023-078378", "TRIPOD+AI statement: Updated guidance for reporting clinical prediction models that use regression or machine learning methods"),
}

FETCH_FIELDS = ("type", "author", "issued", "container-title", "volume", "issue", "page", "DOI", "URL", "publisher", "number")
TAG = re.compile(r"<[^>]+>")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", TAG.sub("", s)).strip()


def fetch_csl(doi: str) -> dict:
    r = requests.get(
        f"https://doi.org/{doi}",
        headers={"Accept": "application/vnd.citationstyles.csl+json", "User-Agent": UA},
        timeout=30,
        verify=certifi.where(),
    )
    r.raise_for_status()
    return r.json()


def normalize(item_id: str, raw: dict, title: str | None, doi: str) -> dict:
    out: dict = {"id": item_id}
    for k in FETCH_FIELDS:
        if k in raw and raw[k] not in (None, "", []):
            out[k] = raw[k]
    out["title"] = title or _clean(raw["title"])
    if "container-title" in out:
        out["container-title"] = _clean(out["container-title"] if isinstance(out["container-title"], str) else out["container-title"][0])
    if "page" in out:
        out["page"] = str(out["page"]).replace("--", "–")
    # Keep a single issued year/date-parts block
    if "issued" in out:
        dp = out["issued"].get("date-parts", [[None]])[0]
        out["issued"] = {"date-parts": [[int(x) for x in dp if x]]}
    out["author"] = [
        {"family": a["family"], "given": a.get("given", "")} if "family" in a else {"literal": a.get("name", "")}
        for a in out.get("author", [])
    ]
    out["DOI"] = doi  # canonical case as registered/cited
    out["URL"] = f"https://doi.org/{doi}"
    # Only publication types we render
    out["type"] = "article-journal" if out.get("type") not in ("article-journal", "paper-conference", "chapter", "dataset", "report") else out["type"]
    return out


# Corrections to registry metadata (checked against the verified list in docs/fuentes).
FIX: dict[str, dict] = {
    "barocas2016": {"author": [{"family": "Barocas", "given": "Solon"}, {"family": "Selbst", "given": "Andrew D."}], "container-title": "California Law Review", "volume": "104", "issue": "3", "page": "671–732"},
    "ncdrisc2024": {"author": [{"literal": "NCD Risk Factor Collaboration (NCD-RisC)"}]},
    "sweeney2002": {"author": [{"family": "Sweeney", "given": "Latanya"}], "issue": "5"},
    "kamiran2012": {"issued": {"date-parts": [[2012]]}},
    "kansagara2011": {"page": "1688–1698"},
    "gianfrancesco2018": {"page": "1544–1547"},
    "mateedulsatit2026": {"page": "e102146"},
    "strack2014": {"page": "781670"},
    "huang2021": {"page": "96"},
    "mokander2021": {"page": "44"},
    "rocher2019": {"page": "3069"},
    "raza2022": {"page": "100100"},
}


# Landing pages that open for automated clients where the DOI's publisher answers 403 to bots
# (checked 2026-12-02 with requests and WebFetch). The DOI stays in the item; the bibliography
# prints open_url when link_policy="open" (default) and the DOI link when link_policy="doi".
PMC = "https://pmc.ncbi.nlm.nih.gov/articles/"
OPEN_URL: dict[str, str] = {
    "char2018": PMC + "PMC5962261/",
    "chen2021": PMC + "PMC8362902/",
    "gianfrancesco2018": PMC + "PMC6347576/",
    "goddard2012": PMC + "PMC3240751/",
    "kansagara2011": PMC + "PMC3603349/",
    "rajkomar2018": PMC + "PMC6594166/",
    "strack2014": PMC + "PMC3996476/",
    "chouldechova2017": "https://arxiv.org/abs/1703.00056",
    "mehrabi2021": "https://arxiv.org/abs/1908.09635",
    "mitchell2019": "https://arxiv.org/abs/1810.03993",
    "raji2020": "https://arxiv.org/abs/2001.00973",
    "sweeney2002": "https://dataprivacylab.org/dataprivacy/projects/kanonymity/kanonymity.pdf",
    "obermeyer2019": "https://api.crossref.org/works/10.1126/science.aax2342",
    "vyas2020": "https://api.crossref.org/works/10.1056/NEJMms2004740",
}


NO_ISSUE = {"huang2021", "rocher2019"}


def A(family: str, given: str) -> dict:
    return {"family": family, "given": given}


HAND: list[dict] = [
    {"id": "clore2014", "type": "dataset", "title": "Diabetes 130-US hospitals for years 1999–2008", "author": [A("Clore", "John"), A("Cios", "Krzysztof"), A("DeShazo", "Jon"), A("Strack", "Beata")], "issued": {"date-parts": [[2014]]}, "publisher": "UCI Machine Learning Repository", "genre": "Conjunto de datos", "DOI": "10.24432/C5230J", "URL": "https://doi.org/10.24432/C5230J"},
    {"id": "hardt2016", "type": "paper-conference", "title": "Equality of opportunity in supervised learning", "author": [A("Hardt", "Moritz"), A("Price", "Eric"), A("Srebro", "Nathan")], "issued": {"date-parts": [[2016]]}, "container-title": "Advances in Neural Information Processing Systems", "volume": "29", "page": "3315–3323", "DOI": "10.48550/arXiv.1610.02413", "URL": "https://doi.org/10.48550/arXiv.1610.02413"},
    {"id": "agarwal2018", "type": "paper-conference", "title": "A reductions approach to fair classification", "author": [A("Agarwal", "Alekh"), A("Beygelzimer", "Alina"), A("Dudík", "Miroslav"), A("Langford", "John"), A("Wallach", "Hanna")], "issued": {"date-parts": [[2018]]}, "container-title": "Proceedings of the 35th International Conference on Machine Learning", "volume": "80", "page": "60–69", "DOI": "10.48550/arXiv.1803.02453", "URL": "https://doi.org/10.48550/arXiv.1803.02453"},
    {"id": "lundberg2017", "type": "paper-conference", "title": "A unified approach to interpreting model predictions", "author": [A("Lundberg", "Scott M."), A("Lee", "Su-In")], "issued": {"date-parts": [[2017]]}, "container-title": "Advances in Neural Information Processing Systems", "volume": "30", "page": "4765–4774", "DOI": "10.48550/arXiv.1705.07874", "URL": "https://doi.org/10.48550/arXiv.1705.07874"},
    {"id": "kleinberg2017", "type": "paper-conference", "title": "Inherent trade-offs in the fair determination of risk scores", "author": [A("Kleinberg", "Jon"), A("Mullainathan", "Sendhil"), A("Raghavan", "Manish")], "issued": {"date-parts": [[2017]]}, "container-title": "8th Innovations in Theoretical Computer Science Conference (ITCS 2017)", "volume": "67", "page": "43:1–43:23", "publisher": "Schloss Dagstuhl – Leibniz-Zentrum für Informatik", "editor": [A("Papadimitriou", "Christos H.")], "DOI": "10.4230/LIPIcs.ITCS.2017.43", "URL": "https://doi.org/10.4230/LIPIcs.ITCS.2017.43"},
    {"id": "raji2020", "type": "paper-conference", "title": "Closing the AI accountability gap: Defining an end-to-end framework for internal algorithmic auditing", "author": [A("Raji", "Inioluwa Deborah"), A("Smart", "Andrew"), A("White", "Rebecca N."), A("Mitchell", "Margaret"), A("Gebru", "Timnit"), A("Hutchinson", "Ben"), A("Smith-Loud", "Jamila"), A("Theron", "Daniel"), A("Barnes", "Parker")], "issued": {"date-parts": [[2020]]}, "container-title": "Proceedings of the 2020 Conference on Fairness, Accountability, and Transparency", "page": "33–44", "publisher": "ACM", "DOI": "10.1145/3351095.3372873", "URL": "https://doi.org/10.1145/3351095.3372873"},
    {"id": "mitchell2019", "type": "paper-conference", "title": "Model cards for model reporting", "author": [A("Mitchell", "Margaret"), A("Wu", "Simone"), A("Zaldivar", "Andrew"), A("Barnes", "Parker"), A("Vasserman", "Lucy"), A("Hutchinson", "Ben"), A("Spitzer", "Elena"), A("Raji", "Inioluwa Deborah"), A("Gebru", "Timnit")], "issued": {"date-parts": [[2019]]}, "container-title": "Proceedings of the Conference on Fairness, Accountability, and Transparency", "page": "220–229", "publisher": "ACM", "DOI": "10.1145/3287560.3287596", "URL": "https://doi.org/10.1145/3287560.3287596"},
    {"id": "alzanbouri2024", "type": "paper-conference", "title": "Equity in healthcare: Analyzing disparities in machine learning predictions of diabetic patient readmissions", "author": [A("Al-Zanbouri", "Zainab"), A("Sharma", "Gaurav"), A("Raza", "Shaina")], "issued": {"date-parts": [[2024]]}, "container-title": "2024 IEEE 12th International Conference on Healthcare Informatics (ICHI)", "page": "660–669", "publisher": "IEEE", "DOI": "10.1109/ICHI61247.2024.00105", "URL": "https://doi.org/10.1109/ICHI61247.2024.00105"},
    {"id": "weerts2023", "type": "article-journal", "title": "Fairlearn: Assessing and improving fairness of AI systems", "author": [A("Weerts", "Hilde"), A("Dudík", "Miroslav"), A("Edgar", "Richard"), A("Jalali", "Adrin"), A("Lutz", "Roman"), A("Madaio", "Michael")], "issued": {"date-parts": [[2023]]}, "container-title": "Journal of Machine Learning Research", "volume": "24", "issue": "257", "page": "1–8", "URL": "https://jmlr.org/papers/v24/23-0389.html"},
    {"id": "ue2024_1689", "type": "report", "title": "Reglamento (UE) 2024/1689 del Parlamento Europeo y del Consejo, de 13 de junio de 2024, por el que se establecen normas armonizadas en materia de inteligencia artificial (Reglamento de Inteligencia Artificial)", "author": [{"literal": "Parlamento Europeo y Consejo de la Unión Europea"}], "issued": {"date-parts": [[2024]]}, "publisher": "Diario Oficial de la Unión Europea", "number": "L 2024/1689", "URL": "http://data.europa.eu/eli/reg/2024/1689/oj"},
    {"id": "ue2026_1744", "type": "report", "title": "Reglamento (UE) 2026/1744 del Parlamento Europeo y del Consejo, de 8 de julio de 2026, por el que se modifican los Reglamentos (UE) 2024/1689, (UE) 2018/1139 y (UE) 2023/1230 en lo que respecta a la simplificación de la aplicación de normas armonizadas en materia de inteligencia artificial", "author": [{"literal": "Parlamento Europeo y Consejo de la Unión Europea"}], "issued": {"date-parts": [[2026]]}, "publisher": "Diario Oficial de la Unión Europea", "number": "L 2026/1744", "URL": "http://data.europa.eu/eli/reg/2026/1744/oj"},
    {"id": "who2021", "type": "report", "title": "Ethics and governance of artificial intelligence for health: WHO guidance", "author": [{"literal": "World Health Organization"}], "issued": {"date-parts": [[2021]]}, "publisher": "World Health Organization", "URL": "https://iris.who.int/handle/10665/341996"},
    {"id": "unesco2021", "type": "report", "title": "Recomendación sobre la ética de la inteligencia artificial", "author": [{"literal": "UNESCO"}], "issued": {"date-parts": [[2021]]}, "publisher": "UNESCO", "URL": "https://digitallibrary.un.org/record/4062376"},
    {"id": "rgpd2016", "type": "report", "title": "Reglamento (UE) 2016/679 del Parlamento Europeo y del Consejo, de 27 de abril de 2016, relativo a la protección de las personas físicas en lo que respecta al tratamiento de datos personales y a la libre circulación de estos datos (Reglamento general de protección de datos)", "author": [{"literal": "Parlamento Europeo y Consejo de la Unión Europea"}], "issued": {"date-parts": [[2016]]}, "publisher": "Diario Oficial de la Unión Europea", "number": "L 119", "URL": "http://data.europa.eu/eli/reg/2016/679/oj"},
    {"id": "nist2023airmf", "type": "report", "title": "Artificial intelligence risk management framework (AI RMF 1.0)", "author": [A("Tabassi", "Elham")], "issued": {"date-parts": [[2023]]}, "publisher": "National Institute of Standards and Technology", "number": "NIST AI 100-1", "DOI": "10.6028/NIST.AI.100-1", "URL": "https://doi.org/10.6028/NIST.AI.100-1", "open_url": "https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf"},
    {"id": "iso42001", "type": "report", "title": "ISO/IEC 42001:2023: Information technology — Artificial intelligence — Management system", "author": [{"literal": "International Organization for Standardization"}], "issued": {"date-parts": [[2023]]}, "publisher": "International Organization for Standardization", "URL": "https://www.bsigroup.com/en-GB/products-and-services/standards/iso-42001-ai-management-system/", "official_url": "https://www.iso.org/standard/81230.html"},
    {"id": "edpb2018automated", "type": "report", "title": "Guidelines on automated individual decision-making and profiling for the purposes of Regulation 2016/679 (WP251rev.01)", "author": [{"literal": "Article 29 Data Protection Working Party"}], "issued": {"date-parts": [[2018]]}, "URL": "https://ec.europa.eu/newsroom/article29/items/612053"},
]


def main() -> int:
    items = []
    for item_id, (doi, title) in FETCH.items():
        try:
            it = normalize(item_id, fetch_csl(doi), title, doi)
            it.update(FIX.get(item_id, {}))
            if item_id in NO_ISSUE:  # article-numbered journals: the registry reports a spurious issue "1"
                it.pop("issue", None)
            if "issued" in it:  # year only (APA in-text uses the year)
                it["issued"] = {"date-parts": [[it["issued"]["date-parts"][0][0]]]}
            if "page" in it:
                it["page"] = it["page"].replace("-", "–")
            items.append(it)
            print("ok  ", item_id)
        except Exception as e:  # noqa: BLE001 - report and continue so one bad DOI is visible
            print("FAIL", item_id, doi, e, file=sys.stderr)
            return 1
    items.extend(HAND)
    for it in items:
        if it["id"] in OPEN_URL:
            it["open_url"] = OPEN_URL[it["id"]]
    items.sort(key=lambda i: i["id"])
    OUT.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(len(items), "items ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
