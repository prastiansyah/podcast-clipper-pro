"""
emoji_triggers_en.py — English Geopolitical & Political Podcast
Trigger words → emoji untuk konten seperti Lex Fridman, Peter Zeihan,
Mearsheimer, Col. Douglas Macgregor, Scott Ritter, Ray Dalio, Tucker Carlson
"""

from typing import Optional

# ─────────────────────────────────────────────────────────────
# TRIGGER DATABASE — 40+ emoji, 1200+ keywords
# ─────────────────────────────────────────────────────────────

EMOJI_TRIGGERS_EN: dict[str, list[str]] = {

    # ── WAR & CONFLICT ──────────────────────────────────────
    "⚔️": [
        "war", "warfare", "battle", "combat", "conflict", "fighting", "fought",
        "troops", "soldiers", "military", "armed", "invasion", "invade", "invaded",
        "offensive", "counteroffensive", "frontline", "front line", "ground war",
        "proxy war", "civil war", "world war", "total war", "air war", "hybrid war",
        "drone war", "trench", "siege", "blitzkrieg", "artillery", "shelling",
        "bombardment", "airstrike", "air strike", "carpet bombing", "firestorm",
        "occupation", "occupied", "liberate", "liberation", "resistance", "insurgency",
        "guerrilla", "partisan", "militia", "mercenary", "wagner", "blackwater",
        "casualties", "killed", "wounded", "dead", "fallen", "veteran",
    ],

    # ── NUCLEAR & WMD ────────────────────────────────────────
    "☢️": [
        "nuclear", "nuke", "nukes", "nuclear war", "nuclear strike", "nuclear weapon",
        "atomic", "hydrogen bomb", "thermonuclear", "warhead", "warheads",
        "radiation", "radioactive", "fallout", "meltdown", "chernobyl", "fukushima",
        "missile", "ballistic missile", "ICBM", "hypersonic", "cruise missile",
        "nuclear deterrence", "MAD", "mutually assured", "first strike", "second strike",
        "nuclear threshold", "tactical nuclear", "dirty bomb", "WMD",
        "weapons of mass", "chemical weapon", "biological weapon",
        "nonproliferation", "nuclear deal", "JCPOA", "START treaty",
    ],

    # ── GEOPOLITICS & EMPIRE ─────────────────────────────────
    "🌍": [
        "geopolitics", "geopolitical", "empire", "imperial", "imperialism",
        "hegemony", "hegemon", "superpower", "great power", "great power competition",
        "unipolar", "multipolar", "bipolar", "world order", "new world order",
        "rules based order", "international order", "sphere of influence",
        "balance of power", "power vacuum", "power shift", "declining power",
        "rising power", "pivot", "encirclement", "containment", "deterrence",
        "alliance", "bloc", "axis", "coalition", "NATO", "BRICS", "SCO",
        "global south", "west", "east", "global order", "world domination",
        "influence", "soft power", "hard power", "projection",
    ],

    # ── COLLAPSE & CRISIS ────────────────────────────────────
    "🔥": [
        "collapse", "collapsing", "collapsed", "crumbling", "falling apart",
        "crisis", "catastrophe", "catastrophic", "disaster", "disastrous",
        "meltdown", "breakdown", "implosion", "explosion", "chaos", "chaotic",
        "unstable", "instability", "fragile", "failed state", "state failure",
        "revolution", "uprising", "revolt", "rebellion", "coup", "overthrow",
        "regime change", "fall of", "end of", "death of", "dying", "terminal",
        "existential", "existential threat", "point of no return", "tipping point",
        "breaking point", "unprecedented", "historic", "never seen before",
        "worst ever", "most dangerous", "on the brink", "edge of",
    ],

    # ── INTELLIGENCE & DEEP STATE ────────────────────────────
    "👁️": [
        "CIA", "FBI", "NSA", "MI6", "Mossad", "FSB", "SVR", "GRU", "intelligence",
        "spy", "spying", "espionage", "surveillance", "wiretapping", "intercept",
        "classified", "declassified", "leaked", "whistleblower", "deep state",
        "shadow government", "black ops", "covert", "clandestine", "secret",
        "operation", "false flag", "psyop", "psychological operation",
        "propaganda", "disinformation", "misinformation", "narrative control",
        "censorship", "cover up", "conspiracy", "hidden agenda", "manipulation",
        "infiltrate", "mole", "double agent", "asset", "handler",
    ],

    # ── ECONOMY & SANCTIONS ─────────────────────────────────
    "💰": [
        "sanctions", "sanctioned", "economic war", "trade war", "tariff", "tariffs",
        "embargo", "blockade", "freeze", "frozen assets", "SWIFT", "dedollarization",
        "petrodollar", "dollar hegemony", "reserve currency", "dollar collapse",
        "debt trap", "debt ceiling", "national debt", "sovereign debt", "default",
        "recession", "depression", "hyperinflation", "inflation", "stagflation",
        "crash", "market crash", "financial crisis", "bank run", "bank collapse",
        "GDP", "economic collapse", "deindustrialization", "supply chain",
        "energy crisis", "oil price", "gas price", "commodity", "gold standard",
        "CBDC", "digital currency", "bitcoin", "crypto", "Bretton Woods",
    ],

    # ── ELECTIONS & DEMOCRACY ────────────────────────────────
    "🗳️": [
        "election", "elections", "vote", "voting", "voter", "ballot", "rigged",
        "fraud", "stolen election", "election interference", "gerrymandering",
        "democracy", "democratic", "autocracy", "authoritarianism", "dictatorship",
        "president", "presidential", "congress", "senate", "parliament",
        "incumbent", "candidate", "campaign", "swing state", "electoral college",
        "poll", "polling", "approval rating", "impeach", "impeachment",
        "term limits", "two-party", "opposition", "protest vote", "populism",
    ],

    # ── LEADERS & POWER ─────────────────────────────────────
    "👑": [
        "Putin", "Xi Jinping", "Biden", "Trump", "Zelensky", "Netanyahu",
        "Macron", "Erdogan", "MBS", "Kim Jong", "Khamenei", "Modi",
        "dictator", "authoritarian", "strongman", "leader", "ruler",
        "oligarch", "oligarchy", "kleptocracy", "regime", "administration",
        "white house", "kremlin", "politburo", "deep state",
        "elite", "globalist", "establishment", "neocon", "neoconservative",
        "hawkish", "dovish", "warmonger", "warhawk", "peacenik",
    ],

    # ── MILITARY POWER ──────────────────────────────────────
    "🛡️": [
        "pentagon", "defense", "defence", "military spending", "defense budget",
        "arms race", "rearmament", "rearming", "buildup", "military buildup",
        "navy", "naval", "carrier", "aircraft carrier", "destroyer", "submarine",
        "air force", "fighter jet", "stealth", "F-35", "F-16", "bomber", "B-52",
        "army", "infantry", "special forces", "delta force", "navy seals",
        "cyber warfare", "cyberattack", "hacking", "sabotage",
        "space force", "satellite", "GPS", "electronic warfare",
        "patriot", "S-400", "anti-missile", "shield",
    ],

    # ── TERRORISM & EXTREMISM ───────────────────────────────
    "💣": [
        "terrorism", "terrorist", "terror attack", "ISIS", "ISIL", "Al-Qaeda",
        "Hamas", "Hezbollah", "Taliban", "jihad", "jihadist", "extremism",
        "radicalization", "suicide bomber", "IED", "explosion", "bomb",
        "assassination", "assassinated", "targeted killing", "drone strike",
        "hostage", "kidnapping", "hostage crisis", "prisoner exchange",
        "war on terror", "counterterrorism", "state terrorism",
    ],

    # ── ENERGY & RESOURCES ──────────────────────────────────
    "🛢️": [
        "oil", "gas", "natural gas", "petroleum", "OPEC", "energy",
        "pipeline", "Nord Stream", "energy dependence", "energy independence",
        "LNG", "shale", "fracking", "fossil fuel", "carbon", "coal",
        "nuclear energy", "renewable", "energy transition", "green energy",
        "power grid", "electricity", "blackout", "energy crisis",
        "strategic reserve", "oil embargo", "price cap", "energy weapon",
        "rare earth", "lithium", "semiconductor", "chip", "chips",
    ],

    # ── DIPLOMACY & DEALS ───────────────────────────────────
    "🤝": [
        "deal", "agreement", "treaty", "accord", "ceasefire", "truce",
        "peace talks", "peace deal", "negotiation", "negotiate", "diplomat",
        "diplomacy", "diplomatic", "summit", "meeting", "talks",
        "G7", "G20", "UN", "United Nations", "Security Council", "veto",
        "resolution", "declaration", "communique", "framework",
        "normalization", "recognition", "Abraham Accords", "Oslo",
        "Minsk", "sanctions relief", "prisoner swap",
    ],

    # ── TERRITORY & BORDERS ─────────────────────────────────
    "🗺️": [
        "territory", "territorial", "annexation", "annex", "annexed",
        "border", "borders", "disputed territory", "occupied territory",
        "sovereignty", "sovereign", "independence", "secession", "separatist",
        "autonomous", "autonomy", "partition", "buffer zone", "no-man's-land",
        "demilitarized zone", "DMZ", "red line", "buffer state",
        "Crimea", "Donbas", "Taiwan Strait", "South China Sea",
        "Kashmir", "Palestine", "West Bank", "Gaza", "Golan",
        "NATO expansion", "EU expansion", "encroachment",
    ],

    # ── PROPAGANDA & MEDIA ──────────────────────────────────
    "📡": [
        "propaganda", "narrative", "mainstream media", "MSM", "fake news",
        "misinformation", "disinformation", "information war", "psyop",
        "censorship", "banned", "suppressed", "silenced", "deplatformed",
        "state media", "RT", "CCTV", "Voice of America", "BBC",
        "social media", "algorithm", "shadow ban", "fact check",
        "deep fake", "AI generated", "manufactured consent",
        "talking points", "spin", "framing", "bias", "agenda",
    ],

    # ── CHINA & ASIA PACIFIC ────────────────────────────────
    "🐉": [
        "China", "Chinese", "Beijing", "CCP", "Communist Party",
        "Taiwan", "Taiwan Strait", "One China", "invasion of Taiwan",
        "South China Sea", "nine dash line", "island building",
        "Huawei", "TikTok", "tech war", "decoupling",
        "Belt and Road", "debt trap diplomacy", "China threat",
        "PLA", "People's Liberation Army", "PLAN",
        "Hong Kong", "Xinjiang", "Uyghur", "Tibet",
        "Japan", "South Korea", "Philippines", "QUAD", "AUKUS",
    ],

    # ── RUSSIA & EASTERN EUROPE ─────────────────────────────
    "🐻": [
        "Russia", "Russian", "Moscow", "Kremlin", "Soviet", "USSR",
        "Ukraine", "Ukrainian", "Kyiv", "Donbas", "Crimea",
        "NATO expansion", "Article 5", "Zelensky", "Putin",
        "oligarch", "FSB", "GRU", "Wagner", "Prigozhin",
        "sanctions", "ruble", "gas pipeline", "Nord Stream",
        "Belarus", "Moldova", "Georgia", "Baltic states",
        "frozen conflict", "special operation", "denazification",
    ],

    # ── MIDDLE EAST ─────────────────────────────────────────
    "🌙": [
        "Israel", "Palestine", "Gaza", "West Bank", "Hamas", "Hezbollah",
        "Iran", "nuclear deal", "JCPOA", "Mossad", "IDF",
        "Saudi Arabia", "MBS", "OPEC", "petrodollar",
        "Syria", "Assad", "Iraq", "Afghanistan", "Yemen",
        "Houthi", "Red Sea", "Strait of Hormuz",
        "Abraham Accords", "normalization", "two-state solution",
        "settler", "occupation", "genocide", "ethnic cleansing",
        "Arab Spring", "regime change", "proxy war",
    ],

    # ── US POLITICS ─────────────────────────────────────────
    "🦅": [
        "America", "American", "United States", "Washington DC",
        "Republican", "Democrat", "GOP", "MAGA", "deep state",
        "Congress", "Senate", "House", "Supreme Court",
        "constitution", "second amendment", "first amendment",
        "impeachment", "indictment", "prosecution", "conviction",
        "foreign policy", "isolationist", "interventionist",
        "military industrial complex", "Eisenhower", "neocon",
        "globalist", "nationalist", "America first",
        "CIA", "FBI", "NSA", "intelligence community",
    ],

    # ── ECONOMY COLLAPSE ────────────────────────────────────
    "📉": [
        "recession", "depression", "crash", "collapse", "default",
        "debt", "deficit", "inflation", "hyperinflation", "stagflation",
        "unemployment", "poverty", "inequality", "wealth gap",
        "billionaire", "oligarch", "corruption", "money laundering",
        "tax haven", "offshore", "Panama Papers", "dark money",
        "Federal Reserve", "central bank", "interest rate", "rate hike",
        "quantitative easing", "money printer", "bailout", "too big to fail",
        "bank collapse", "SVB", "Lehman", "financial contagion",
    ],

    # ── SHOCKING REVELATIONS ────────────────────────────────
    "😱": [
        "shocking", "bombshell", "explosive", "leaked", "exposed", "revealed",
        "declassified", "whistleblower", "confession", "admitted", "admitted to",
        "never before seen", "for the first time", "nobody knew", "nobody knows",
        "they don't want you to know", "secret", "hidden", "buried",
        "cover-up", "coverup", "lies", "lied", "caught lying",
        "false", "fabricated", "manufactured", "staged",
        "unbelievable", "insane", "mind-blowing", "jaw-dropping",
        "this is real", "actually happened", "truth is",
    ],

    # ── STRONG OPINIONS ─────────────────────────────────────
    "🔥": [
        "wrong", "completely wrong", "totally wrong", "nonsense", "absurd",
        "ridiculous", "idiotic", "stupid", "foolish", "dangerous",
        "disaster", "catastrophe", "mistake", "biggest mistake",
        "should have", "could have", "never should", "warned them",
        "I told you", "as I predicted", "just as I said",
        "fundamental problem", "root cause", "real reason",
        "let me be clear", "the truth is", "here's the thing",
        "what people don't understand", "what the media won't tell you",
    ],

    # ── PREDICTION & FUTURE ─────────────────────────────────
    "🔮": [
        "predict", "prediction", "forecast", "foresee", "anticipate",
        "coming", "incoming", "next", "future", "eventually",
        "inevitably", "unavoidable", "unstoppable", "trajectory",
        "in the next", "within years", "by 2030", "by 2025",
        "trend", "trajectory", "direction", "where this is heading",
        "end game", "endgame", "final outcome", "long term",
        "historical analogy", "repeat of", "like in", "reminds me of",
    ],

    # ── HISTORICAL PARALLELS ────────────────────────────────
    "📜": [
        "history", "historical", "historically", "precedent",
        "like Hitler", "like Stalin", "Nazi", "fascist", "communist",
        "Cold War", "Cold War 2", "new Cold War", "like Vietnam",
        "like Iraq", "like Afghanistan", "Munich moment", "appeasement",
        "Versailles", "Treaty of", "Congress of Vienna",
        "Roman Empire", "British Empire", "decline of",
        "Thucydides trap", "Kindleberger trap", "power transition",
        "repeating history", "lessons of history", "never learn",
    ],

    # ── STRATEGY & ANALYSIS ─────────────────────────────────
    "♟️": [
        "strategy", "strategic", "strategically", "geostrategy",
        "checkmate", "game theory", "prisoner's dilemma",
        "red line", "deterrence", "coercion", "leverage",
        "asymmetric", "asymmetric warfare", "grey zone",
        "hybrid warfare", "lawfare", "economic coercion",
        "escalation", "escalation ladder", "escalate", "de-escalate",
        "miscalculation", "miscalculate", "blunder", "strategic blunder",
        "overextension", "imperial overstretch", "hubris",
    ],

    # ── POPULATION & DEMOGRAPHICS ───────────────────────────
    "📊": [
        "demographics", "demographic", "population", "birth rate", "fertility",
        "aging population", "decline", "population collapse",
        "migration", "immigration", "emigration", "refugee", "asylum",
        "brain drain", "labor shortage", "workforce",
        "urbanization", "rural", "inequality", "poverty trap",
        "middle class", "working class", "elite", "underclass",
    ],

    # ── TECHNOLOGY & FUTURE WAR ─────────────────────────────
    "🤖": [
        "AI", "artificial intelligence", "drone", "drones", "autonomous",
        "robot", "robotic", "unmanned", "swarm", "drone swarm",
        "cyber", "cyberattack", "hacking", "malware", "ransomware",
        "space", "satellite", "anti-satellite", "starlink", "GPS jamming",
        "5G", "6G", "semiconductor", "chips", "chip war",
        "quantum", "quantum computing", "encryption",
        "surveillance state", "social credit", "facial recognition",
        "bioweapon", "gain of function", "lab leak", "CRISPR",
    ],

    # ── STRONG LANGUAGE ─────────────────────────────────────
    "💥": [
        "explode", "explosion", "detonate", "blow up", "devastating",
        "destroy", "destroyed", "obliterate", "annihilate", "wipe out",
        "massacre", "genocide", "ethnic cleansing", "war crime",
        "atrocity", "atrocities", "slaughter", "carnage", "bloodbath",
        "unprecedented", "never before", "historic defeat", "humiliation",
        "total failure", "complete collapse", "absolute disaster",
    ],

    # ── MONEY & POWER ───────────────────────────────────────
    "💵": [
        "trillion", "billion", "billion dollars", "trillion dollars",
        "wealth", "richest", "billionaire", "Jeff Bezos", "Elon Musk",
        "BlackRock", "Vanguard", "Goldman Sachs", "JP Morgan",
        "IMF", "World Bank", "BIS", "central bank", "Fed",
        "financial system", "global finance", "Davos", "WEF",
        "Klaus Schwab", "great reset", "build back better",
        "ESG", "social credit", "digital ID",
    ],

    # ── MORAL & ETHICAL ─────────────────────────────────────
    "⚖️": [
        "war crime", "war crimes", "ICC", "international court",
        "accountability", "justice", "impunity", "illegal", "unlawful",
        "human rights", "violation", "torture", "prisoner",
        "civilian", "civilian casualties", "collateral damage",
        "proportionality", "international law", "Geneva Convention",
        "moral", "morality", "ethical", "unethical",
        "good vs evil", "right side of history",
    ],

    # ── ENERGY WEAPONS ──────────────────────────────────────
    "⚡": [
        "EMP", "electromagnetic pulse", "grid attack", "power grid",
        "infrastructure", "critical infrastructure", "sabotage",
        "pipeline explosion", "Nord Stream", "underwater cable",
        "internet cable", "blackout", "grid down",
        "energy weapon", "food weapon", "weaponize", "weaponized",
        "coercion", "leverage", "pressure",
    ],

    # ── KEY TURNING POINTS ──────────────────────────────────
    "🎯": [
        "turning point", "game changer", "everything changed",
        "before and after", "never the same", "watershed moment",
        "pivotal", "decisive", "decisive moment", "crossroads",
        "no going back", "point of no return", "moment of truth",
        "defining moment", "historic moment", "landmark",
        "breakthrough", "breakthrough moment", "paradigm shift",
    ],
}

# ─────────────────────────────────────────────────────────────
# PUBLIC API
# ─────────────────────────────────────────────────────────────

def detect_emoji_en(text: str) -> Optional[str]:
    """Detect emoji dari teks English. Return emoji pertama yang cocok."""
    lower = text.lower()
    for emoji, keywords in EMOJI_TRIGGERS_EN.items():
        for kw in keywords:
            if kw.lower() in lower:
                return emoji
    return None


def detect_emoji_for_word_en(word: str, context: str = "") -> Optional[str]:
    """Detect emoji untuk satu kata + konteks sekitarnya (English)."""
    search_text = (word + " " + context).lower()
    for emoji, keywords in EMOJI_TRIGGERS_EN.items():
        for kw in keywords:
            if kw.lower() in search_text:
                return emoji
    return None


def get_all_keywords_en() -> list[str]:
    """Return semua keyword English yang terdaftar."""
    return [kw for kws in EMOJI_TRIGGERS_EN.values() for kw in kws]


if __name__ == "__main__":
    total = sum(len(v) for v in EMOJI_TRIGGERS_EN.values())
    print(f"✅ {len(EMOJI_TRIGGERS_EN)} emoji, {total} trigger words (EN)")
    # Test
    tests = [
        "Russia invaded Ukraine and NATO responded",
        "The nuclear deterrence strategy has failed",
        "CIA leaked documents reveal deep state operation",
        "China's economy is collapsing under sanctions",
        "This is a turning point in world history",
    ]
    for t in tests:
        e = detect_emoji_en(t)
        print(f"  {e} ← {t[:50]}")