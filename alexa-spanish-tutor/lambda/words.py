"""Vocabulary pool for the Spanish Morning Tutor Alexa skill.

Each entry is a useful everyday Spanish word with its English meaning and a
plain-English pronunciation hint that Alexa can read aloud clearly.

The skill teaches 5 words each morning. The set rotates every day so learners
get fresh vocabulary, and it is chosen deterministically from the date so the
same day always yields the same five words (useful for a shared household or
for revising "yesterday's words").
"""

# (spanish, english, pronunciation hint)
WORDS = [
    ("hola", "hello", "OH-lah"),
    ("gracias", "thank you", "GRAH-see-ahs"),
    ("por favor", "please", "por fah-VOR"),
    ("buenos días", "good morning", "BWEH-nos DEE-ahs"),
    ("adiós", "goodbye", "ah-dee-OHS"),
    ("sí", "yes", "SEE"),
    ("no", "no", "NOH"),
    ("agua", "water", "AH-gwah"),
    ("comida", "food", "koh-MEE-dah"),
    ("casa", "house", "KAH-sah"),
    ("amigo", "friend", "ah-MEE-goh"),
    ("familia", "family", "fah-MEE-lee-ah"),
    ("trabajo", "work", "trah-BAH-hoh"),
    ("tiempo", "time", "tee-EM-poh"),
    ("día", "day", "DEE-ah"),
    ("noche", "night", "NOH-cheh"),
    ("bueno", "good", "BWEH-noh"),
    ("malo", "bad", "MAH-loh"),
    ("grande", "big", "GRAHN-deh"),
    ("pequeño", "small", "peh-KEH-nyoh"),
    ("hoy", "today", "OY"),
    ("mañana", "tomorrow", "mah-NYAH-nah"),
    ("ayer", "yesterday", "ah-YEHR"),
    ("dinero", "money", "dee-NEH-roh"),
    ("calle", "street", "KAH-yeh"),
    ("ciudad", "city", "see-oo-DAHD"),
    ("libro", "book", "LEE-broh"),
    ("perro", "dog", "PEH-rroh"),
    ("gato", "cat", "GAH-toh"),
    ("coche", "car", "KOH-cheh"),
    ("feliz", "happy", "feh-LEES"),
    ("cansado", "tired", "kahn-SAH-doh"),
    ("hambre", "hunger", "AHM-breh"),
    ("por qué", "why", "por KEH"),
    ("porque", "because", "POR-keh"),
    ("ahora", "now", "ah-OH-rah"),
    ("siempre", "always", "see-EM-preh"),
    ("nunca", "never", "NOON-kah"),
    ("ayuda", "help", "ah-YOO-dah"),
    ("perdón", "sorry", "pehr-DOHN"),
]

WORDS_PER_DAY = 5


def words_for_day(day_index):
    """Return the 5 words for a given day.

    ``day_index`` is typically the number of days since the epoch, so the set
    advances by one group every 24 hours and wraps around the whole pool.
    """
    total = len(WORDS)
    groups = total // WORDS_PER_DAY
    if groups == 0:
        return WORDS[:]
    start = (day_index % groups) * WORDS_PER_DAY
    return WORDS[start:start + WORDS_PER_DAY]
