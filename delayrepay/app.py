"""Flask web UI: upload a PDF ticket, review the extracted details and the
identified operator, then jump to the correct Delay Repay portal with a
pre-filled, copy-paste-ready claim summary.

Run with:  python -m delayrepay.app   (then open http://127.0.0.1:5000)
"""

from __future__ import annotations

import os
import tempfile

from flask import Flask, jsonify, redirect, render_template, request, url_for

from .claim import Passenger, per_leg_estimates
from .operators import all_operators
from .pipeline import analyse_pdf, analyse_text
from .ticket import NoTextLayer

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB uploads


@app.route("/")
def index():
    return render_template("index.html", operators=all_operators())


@app.route("/analyze", methods=["POST"])
def analyze():
    delay = _int(request.form.get("delay"), 0)
    check_delay = bool(request.form.get("check"))
    operator_override = request.form.get("operator") or None
    passenger = Passenger(
        name=request.form.get("name", ""),
        email=request.form.get("email", ""),
        postcode=request.form.get("postcode", ""),
    )

    pasted = request.form.get("ticket_text", "").strip()
    upload = request.files.get("ticket")

    try:
        if upload and upload.filename:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                upload.save(tmp.name)
                path = tmp.name
            try:
                analysis = analyse_pdf(path, delay, passenger, operator_override,
                                       check_delay=check_delay)
            finally:
                os.unlink(path)
        elif pasted:
            analysis = analyse_text(pasted, delay, passenger, operator_override,
                                    check_delay=check_delay)
        else:
            return render_template(
                "index.html",
                operators=all_operators(),
                error="Upload a PDF ticket or paste its text to continue.",
            )
    except NoTextLayer:
        return render_template(
            "index.html",
            operators=all_operators(),
            error=(
                "That PDF has no text layer (it looks like a scan or photo). "
                "OCR support needs tesseract/poppler installed; otherwise paste "
                "the ticket details into the text box below."
            ),
        )
    except Exception as exc:  # surface the reason rather than a 500
        return render_template(
            "index.html", operators=all_operators(), error=f"Could not read ticket: {exc}"
        )

    leg_delays = ([dc.delay_minutes for dc in analysis.delay_checks]
                  if analysis.delay_checks else None)
    legs = per_leg_estimates(analysis.ticket, delay, leg_delays) if (
        analysis.ticket.is_multi_leg or analysis.ticket.passengers > 1
    ) else []
    return render_template(
        "result.html",
        ticket=analysis.ticket,
        resolution=analysis.resolution,
        claim=analysis.claim,
        legs=legs,
        analysis=analysis,
        operators=all_operators(),
    )


@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    """JSON API: POST {text, delay, operator?, name?, email?}."""
    data = request.get_json(force=True, silent=True) or {}
    passenger = Passenger(
        name=data.get("name", ""),
        email=data.get("email", ""),
        postcode=data.get("postcode", ""),
    )
    analysis = analyse_text(
        data.get("text", ""),
        _int(data.get("delay"), 0),
        passenger,
        data.get("operator"),
    )
    return jsonify(
        {
            "ticket": analysis.ticket.to_dict(),
            "operator": analysis.resolution.operator.name
            if analysis.resolution.operator
            else None,
            "operator_key": analysis.resolution.operator.key
            if analysis.resolution.operator
            else None,
            "confidence": analysis.resolution.confidence,
            "legs": per_leg_estimates(analysis.ticket, _int(data.get("delay"), 0)),
            "claim": analysis.claim.to_dict() if analysis.claim else None,
        }
    )


def _int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def main():
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=True)


if __name__ == "__main__":
    main()
