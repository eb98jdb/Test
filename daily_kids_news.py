#!/usr/bin/env python3
"""
Daily Kids News Page Generator
Generates an A4 printable HTML page for 10-year-olds with:
  - A top news story
  - A science story
  - A UK football round-up
"""

import anthropic
import datetime
import os
import sys


def generate_section(client: anthropic.Anthropic, section_type: str, date_str: str) -> str:
    """Generate a section of content using Claude and return HTML."""

    prompts = {
        "news": f"""Write a short, engaging world news story suitable for a 10-year-old child. Today is {date_str}.

Choose an interesting, real-world topic (environment, technology, animals, space, culture, inspiring people, etc.).
Write in simple, friendly language a 10-year-old can understand. Keep it positive and educational.
Avoid anything scary, violent, or inappropriate for children.

Output ONLY HTML content (no <html>, <head>, or <body> tags). Use:
- A catchy headline in an <h2> tag
- 2-3 short paragraphs in <p> tags
- Simple vocabulary throughout""",

        "science": f"""Write a short, fun science story or amazing discovery suitable for a 10-year-old child. Today is {date_str}.

Topics could include: space, animals, nature, oceans, the human body, inventions, climate, dinosaurs, etc.
Make it exciting, curious, and educational. Use simple language.

Output ONLY HTML content (no <html>, <head>, or <body> tags). Use:
- A catchy headline in an <h2> tag
- 2-3 short paragraphs in <p> tags
- End with a "Did You Know?" fun fact inside: <p class="fun-fact">🌟 Did You Know? ...</p>""",

        "football": f"""Write a UK football round-up suitable for a 10-year-old child. Today is {date_str}.

Include Premier League highlights: recent match results, a star player moment, and anything exciting.
Use realistic Premier League teams and plausible recent scores if you don't have live data.
Write in simple, enthusiastic language.

Output ONLY HTML content (no <html>, <head>, or <body> tags). Use:
- "⚽ Football Round-Up" as an <h2> heading
- A short HTML table of match results with columns: Home Team | Score | Away Team
- 1-2 short paragraphs <p> about highlights or a player of the week
- Keep it energetic and fun!""",
    }

    with client.messages.stream(
        model="claude-opus-4-6",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompts[section_type]}],
    ) as stream:
        final = stream.get_final_message()

    # Extract text blocks (skip any thinking blocks)
    text_parts = [block.text for block in final.content if block.type == "text"]
    return "\n".join(text_parts)


def build_html(date_str: str, news: str, science: str, football: str) -> str:
    """Assemble the full A4 HTML page."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Kids Daily News &mdash; {date_str}</title>
    <style>
        /* ── A4 page setup ── */
        @page {{
            size: A4;
            margin: 12mm 15mm;
        }}

        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}

        body {{
            font-family: 'Georgia', serif;
            font-size: 10.5pt;
            line-height: 1.55;
            color: #1a1a1a;
            background: #fff;
            width: 210mm;
            min-height: 297mm;
            margin: 0 auto;
            padding: 12mm 15mm;
        }}

        /* ── Masthead ── */
        .masthead {{
            text-align: center;
            border-top: 5px solid #1565c0;
            border-bottom: 3px solid #1565c0;
            padding: 8px 0 6px;
            margin-bottom: 14px;
        }}

        .masthead h1 {{
            font-size: 26pt;
            font-family: 'Arial Black', Arial, sans-serif;
            color: #1565c0;
            letter-spacing: 2px;
            line-height: 1.1;
        }}

        .masthead .tagline {{
            font-size: 9pt;
            color: #555;
            margin-top: 2px;
            font-style: italic;
        }}

        .masthead .date-line {{
            font-size: 9pt;
            color: #888;
            margin-top: 3px;
            font-family: Arial, sans-serif;
        }}

        /* ── Sections ── */
        .section {{
            border: 1.5px solid #ddd;
            border-radius: 6px;
            padding: 10px 13px;
            margin-bottom: 12px;
            page-break-inside: avoid;
        }}

        .section-news    {{ border-left: 6px solid #c0392b; }}
        .section-science {{ border-left: 6px solid #27ae60; }}
        .section-football{{ border-left: 6px solid #1565c0; }}

        .section-label {{
            font-size: 7.5pt;
            font-weight: bold;
            font-family: Arial, sans-serif;
            text-transform: uppercase;
            letter-spacing: 1.2px;
            margin-bottom: 5px;
        }}

        .section-news     .section-label {{ color: #c0392b; }}
        .section-science  .section-label {{ color: #27ae60; }}
        .section-football .section-label {{ color: #1565c0; }}

        h2 {{
            font-size: 13pt;
            font-family: Arial, sans-serif;
            color: #111;
            margin-bottom: 6px;
            line-height: 1.3;
        }}

        p {{
            margin-bottom: 5px;
            font-size: 10.5pt;
        }}

        /* ── Science fun-fact ── */
        .fun-fact {{
            background: #e8f5e9;
            border-left: 4px solid #27ae60;
            padding: 6px 10px;
            border-radius: 4px;
            font-style: italic;
            margin-top: 7px;
            font-size: 10pt;
        }}

        /* ── Football table ── */
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 7px 0;
            font-size: 9.5pt;
            font-family: Arial, sans-serif;
        }}

        th {{
            background: #1565c0;
            color: #fff;
            padding: 4px 8px;
            text-align: left;
        }}

        td {{
            padding: 3px 8px;
            border-bottom: 1px solid #e0e0e0;
        }}

        tr:nth-child(even) td {{ background: #f0f4ff; }}

        /* ── Lists ── */
        ul, ol {{
            padding-left: 18px;
            margin-bottom: 5px;
        }}

        li {{
            margin-bottom: 3px;
            font-size: 10.5pt;
        }}

        /* ── Footer ── */
        .footer {{
            text-align: center;
            font-size: 7.5pt;
            color: #bbb;
            border-top: 1px solid #ddd;
            padding-top: 6px;
            margin-top: 8px;
            font-family: Arial, sans-serif;
        }}

        /* ── Print tweaks ── */
        @media print {{
            body {{ width: 100%; padding: 0; }}
            .section {{ page-break-inside: avoid; }}
        }}
    </style>
</head>
<body>

    <div class="masthead">
        <h1>&#128240; Kids Daily News</h1>
        <div class="tagline">Your world, made simple!</div>
        <div class="date-line">{date_str}</div>
    </div>

    <div class="section section-news">
        <div class="section-label">&#128240; Today&#39;s News</div>
        {news}
    </div>

    <div class="section section-science">
        <div class="section-label">&#128300; Science Corner</div>
        {science}
    </div>

    <div class="section section-football">
        <div class="section-label">&#9917; Football Round-Up</div>
        {football}
    </div>

    <div class="footer">
        Kids Daily News &bull; {date_str} &bull; Print with Ctrl+P (or Cmd+P on Mac) &bull; Happy reading! &#128218;
    </div>

</body>
</html>"""


def main() -> None:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    today = datetime.date.today()
    date_str = today.strftime("%A, %d %B %Y")
    filename = f"kids_news_{today.strftime('%Y%m%d')}.html"

    print(f"Generating Kids Daily News for {date_str} ...")

    print("  📰  Writing news story ...")
    news = generate_section(client, "news", date_str)

    print("  🔬  Writing science story ...")
    science = generate_section(client, "science", date_str)

    print("  ⚽  Writing football round-up ...")
    football = generate_section(client, "football", date_str)

    html = build_html(date_str, news, science, football)

    with open(filename, "w", encoding="utf-8") as fh:
        fh.write(html)

    print(f"\n✅  Saved: {filename}")
    print("   Open the file in a browser, then press Ctrl+P (or Cmd+P) to print your A4 page!")


if __name__ == "__main__":
    main()
