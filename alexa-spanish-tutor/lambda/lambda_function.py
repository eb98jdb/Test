"""AWS Lambda backend for the "Spanish Morning Tutor" Alexa skill.

Every morning the skill teaches five useful Spanish words, then walks the
learner through repeating each one back, one at a time, giving encouraging
feedback along the way.

Conversation flow
-----------------
1. Launch  -> greet in Spanish and teach the 5 words of the day.
2. "Yes"   -> start the practice round: prompt the first word.
3. User repeats each word -> compare against the expected word, praise or
   gently correct, then move on to the next until all five are done.
4. Finish  -> celebrate and close the session.

Built on the standard ASK SDK for Python (ask-sdk-core).
"""

import logging
import time
import unicodedata

from ask_sdk_core.skill_builder import SkillBuilder
from ask_sdk_core.dispatch_components import (
    AbstractRequestHandler,
    AbstractExceptionHandler,
)
from ask_sdk_core.handler_input import HandlerInput
from ask_sdk_core.utils import (
    is_request_type,
    is_intent_name,
    get_slot_value,
)
from ask_sdk_model import Response
from ask_sdk_model.ui import SimpleCard

from words import words_for_day

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SECONDS_PER_DAY = 86400
SKILL_NAME = "Spanish Morning"

# Session attribute keys
ATTR_WORDS = "words"       # list of [spanish, english, pronunciation]
ATTR_INDEX = "index"       # which word we are currently practising
ATTR_STATE = "state"       # "teaching" | "practising"

STATE_TEACHING = "teaching"
STATE_PRACTISING = "practising"


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _today_index():
    """Deterministic day counter used to pick the day's words."""
    return int(time.time() // SECONDS_PER_DAY)


def _normalise(text):
    """Lower-case and strip accents so spoken answers compare leniently."""
    if not text:
        return ""
    text = text.strip().lower()
    text = "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )
    return text


def _teach_speech(words):
    """Build the SSML-friendly text that introduces all five words."""
    parts = [
        "<speak>",
        "<lang xml:lang='es-ES'>Buenos días.</lang> "
        "Here are your five Spanish words for today. ",
    ]
    ordinals = ["Number one", "Number two", "Number three",
                "Number four", "Number five"]
    for i, (spanish, english, pron) in enumerate(words):
        label = ordinals[i] if i < len(ordinals) else f"Number {i + 1}"
        parts.append(
            f"{label}. <lang xml:lang='es-ES'>{spanish}</lang>, "
            f"which means {english}. It is pronounced {pron}. "
            "<break time='400ms'/> "
        )
    parts.append(
        "Now, would you like to practise saying them back to me? "
        "Just say yes to begin.</speak>"
    )
    return "".join(parts)


def _prompt_word_inner(words, index):
    """SSML (without the <speak> wrapper) asking to repeat word ``index``."""
    spanish, english, pron = words[index]
    number = index + 1
    return (
        f"Word {number}. Please repeat after me: "
        f"<lang xml:lang='es-ES'>{spanish}</lang>. "
        f"<break time='300ms'/> That is {pron}, and it means {english}. "
        f"<break time='300ms'/> Now you say it."
    )


def _prompt_word(words, index):
    """Ask the learner to repeat the word at ``index``."""
    return f"<speak>{_prompt_word_inner(words, index)}</speak>"


def _set_words(handler_input, words):
    attrs = handler_input.attributes_manager.session_attributes
    attrs[ATTR_WORDS] = [list(w) for w in words]
    attrs[ATTR_INDEX] = 0
    attrs[ATTR_STATE] = STATE_TEACHING


# --------------------------------------------------------------------------- #
# Request handlers
# --------------------------------------------------------------------------- #

class LaunchRequestHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return is_request_type("LaunchRequest")(handler_input)

    def handle(self, handler_input):
        words = words_for_day(_today_index())
        _set_words(handler_input, words)

        speech = _teach_speech(words)
        card_lines = [f"{s} — {e} ({p})" for s, e, p in words]
        card = SimpleCard(
            "Today's Spanish Words",
            "Your 5 words for today:\n" + "\n".join(card_lines),
        )
        return (
            handler_input.response_builder
            .speak(speech)
            .ask("Would you like to practise? Say yes to begin, or no to finish.")
            .set_card(card)
            .set_should_end_session(False)
            .response
        )


class StartPracticeHandler(AbstractRequestHandler):
    """User said 'yes' after the lesson -> begin the practice round."""

    def can_handle(self, handler_input):
        attrs = handler_input.attributes_manager.session_attributes
        return (
            is_intent_name("AMAZON.YesIntent")(handler_input)
            and attrs.get(ATTR_STATE) == STATE_TEACHING
        )

    def handle(self, handler_input):
        attrs = handler_input.attributes_manager.session_attributes
        words = attrs.get(ATTR_WORDS, [])
        if not words:
            return LaunchRequestHandler().handle(handler_input)

        attrs[ATTR_STATE] = STATE_PRACTISING
        attrs[ATTR_INDEX] = 0
        speech = _prompt_word(words, 0)
        return (
            handler_input.response_builder
            .speak(speech)
            .ask("Say the word when you are ready.")
            .set_should_end_session(False)
            .response
        )


class RepeatWordHandler(AbstractRequestHandler):
    """User is repeating a word back during the practice round."""

    def can_handle(self, handler_input):
        attrs = handler_input.attributes_manager.session_attributes
        return (
            attrs.get(ATTR_STATE) == STATE_PRACTISING
            and is_intent_name("RepeatWordIntent")(handler_input)
        )

    def handle(self, handler_input):
        attrs = handler_input.attributes_manager.session_attributes
        words = attrs.get(ATTR_WORDS, [])
        index = attrs.get(ATTR_INDEX, 0)

        if not words or index >= len(words):
            return _finish(handler_input)

        expected = words[index][0]
        heard = get_slot_value(handler_input, "SpanishWord")
        correct = _normalise(heard) == _normalise(expected)

        if correct:
            feedback = (
                f"<lang xml:lang='es-ES'>¡Muy bien!</lang> "
                f"That is exactly right. "
            )
        else:
            feedback = (
                f"Good try. The word is "
                f"<lang xml:lang='es-ES'>{expected}</lang>. "
            )

        next_index = index + 1
        attrs[ATTR_INDEX] = next_index

        if next_index >= len(words):
            speech = (
                f"<speak>{feedback} "
                "That was the last one. "
                "<lang xml:lang='es-ES'>¡Excelente trabajo!</lang> "
                "You have practised all five words for today. "
                "Come back tomorrow morning for five new words. "
                "<lang xml:lang='es-ES'>¡Hasta mañana!</lang></speak>"
            )
            return (
                handler_input.response_builder
                .speak(speech)
                .set_should_end_session(True)
                .response
            )

        speech = (
            f"<speak>{feedback}{_prompt_word_inner(words, next_index)}</speak>"
        )
        return (
            handler_input.response_builder
            .speak(speech)
            .ask("Say the word when you are ready.")
            .set_should_end_session(False)
            .response
        )


class RepeatLessonHandler(AbstractRequestHandler):
    """Re-read the current word or the whole lesson."""

    def can_handle(self, handler_input):
        return is_intent_name("AMAZON.RepeatIntent")(handler_input)

    def handle(self, handler_input):
        attrs = handler_input.attributes_manager.session_attributes
        words = attrs.get(ATTR_WORDS, [])
        state = attrs.get(ATTR_STATE)

        if not words:
            return LaunchRequestHandler().handle(handler_input)

        if state == STATE_PRACTISING:
            index = min(attrs.get(ATTR_INDEX, 0), len(words) - 1)
            speech = _prompt_word(words, index)
            reprompt = "Say the word when you are ready."
        else:
            speech = _teach_speech(words)
            reprompt = "Would you like to practise? Say yes to begin."

        return (
            handler_input.response_builder
            .speak(speech)
            .ask(reprompt)
            .set_should_end_session(False)
            .response
        )


def _finish(handler_input):
    speech = (
        "<speak>You have finished today's words. "
        "<lang xml:lang='es-ES'>¡Hasta mañana!</lang></speak>"
    )
    return (
        handler_input.response_builder
        .speak(speech)
        .set_should_end_session(True)
        .response
    )


class DeclineOrStopHandler(AbstractRequestHandler):
    """'No', Stop or Cancel -> end politely."""

    def can_handle(self, handler_input):
        return (
            is_intent_name("AMAZON.NoIntent")(handler_input)
            or is_intent_name("AMAZON.StopIntent")(handler_input)
            or is_intent_name("AMAZON.CancelIntent")(handler_input)
        )

    def handle(self, handler_input):
        speech = (
            "<speak>No problem. Keep practising, and see you tomorrow morning. "
            "<lang xml:lang='es-ES'>¡Adiós!</lang></speak>"
        )
        return (
            handler_input.response_builder
            .speak(speech)
            .set_should_end_session(True)
            .response
        )


class HelpHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return is_intent_name("AMAZON.HelpIntent")(handler_input)

    def handle(self, handler_input):
        speech = (
            "<speak>Each morning I teach you five useful Spanish words, then "
            "ask you to repeat each one back to me. To hear the words again, "
            "say repeat. To start practising, say yes. To stop, say stop. "
            "Would you like to practise now?</speak>"
        )
        return (
            handler_input.response_builder
            .speak(speech)
            .ask("Say yes to practise, or stop to quit.")
            .set_should_end_session(False)
            .response
        )


class FallbackHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return is_intent_name("AMAZON.FallbackIntent")(handler_input)

    def handle(self, handler_input):
        attrs = handler_input.attributes_manager.session_attributes
        if attrs.get(ATTR_STATE) == STATE_PRACTISING:
            words = attrs.get(ATTR_WORDS, [])
            index = min(attrs.get(ATTR_INDEX, 0), max(len(words) - 1, 0))
            expected = words[index][0] if words else ""
            speech = (
                f"<speak>I didn't quite catch that. Try saying "
                f"<lang xml:lang='es-ES'>{expected}</lang> once more.</speak>"
            )
            reprompt = "Say the word when you are ready."
        else:
            speech = (
                "<speak>Sorry, I didn't understand. Say yes to practise "
                "today's words, or stop to quit.</speak>"
            )
            reprompt = "Say yes to practise, or stop to quit."
        return (
            handler_input.response_builder
            .speak(speech)
            .ask(reprompt)
            .set_should_end_session(False)
            .response
        )


class SessionEndedHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return is_request_type("SessionEndedRequest")(handler_input)

    def handle(self, handler_input):
        reason = handler_input.request_envelope.request.reason
        logger.info("Session ended: %s", reason)
        return handler_input.response_builder.response


class CatchAllExceptionHandler(AbstractExceptionHandler):
    def can_handle(self, handler_input, exception):
        return True

    def handle(self, handler_input, exception):
        logger.error("Unhandled exception", exc_info=exception)
        speech = (
            "<speak>Sorry, something went wrong. Please try again by saying "
            "open Spanish Morning.</speak>"
        )
        return (
            handler_input.response_builder
            .speak(speech)
            .set_should_end_session(True)
            .response
        )


sb = SkillBuilder()
sb.add_request_handler(LaunchRequestHandler())
sb.add_request_handler(StartPracticeHandler())
sb.add_request_handler(RepeatWordHandler())
sb.add_request_handler(RepeatLessonHandler())
sb.add_request_handler(DeclineOrStopHandler())
sb.add_request_handler(HelpHandler())
sb.add_request_handler(FallbackHandler())
sb.add_request_handler(SessionEndedHandler())
sb.add_exception_handler(CatchAllExceptionHandler())

# AWS Lambda entry point
handler = sb.lambda_handler()
