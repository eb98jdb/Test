# Spanish Morning — Alexa Skill

A custom Alexa skill that teaches you **five useful Spanish words every
morning** and then asks you to **repeat each one back, one at a time**, with
friendly feedback as you go.

## How it works

1. You say **"Alexa, open Spanish Morning."**
2. Alexa greets you (`¡Buenos días!`) and teaches the day's five words —
   each with its English meaning and a pronunciation hint.
3. Alexa asks if you'd like to practise. Say **"yes"**.
4. Alexa prompts you word by word: *"Word one, please repeat after me: hola…
   now you say it."* You say the word back.
5. For each word you get an encouraging `¡Muy bien!` when it matches, or a
   gentle correction if it doesn't — then Alexa moves on to the next word.
6. After all five, Alexa celebrates (`¡Excelente trabajo!`) and invites you
   back tomorrow.

A **fresh set of five words** is selected every day, chosen deterministically
from the date so the whole household hears the same words on the same day and
the pool rotates over time. The vocabulary lives in
[`lambda/words.py`](lambda/words.py) — add or edit entries there (then
regenerate the interaction model, see below).

## Making it happen "every morning"

Alexa skills can't launch themselves, so wire it into a **Routine**:

1. In the **Alexa app**: *More → Routines → +*.
2. **When:** *Schedule* → e.g. 8:00 AM (optionally on weekdays).
3. **Alexa will:** *Custom* → type **"open Spanish Morning"**.
4. Save. Now your lesson starts automatically each morning.

## Project layout

```
alexa-spanish-tutor/
├── skill-package/
│   ├── skill.json                              # skill manifest
│   └── interactionModels/custom/en-US.json     # intents, slots, utterances
└── lambda/
    ├── lambda_function.py                       # request handlers (ASK SDK)
    ├── words.py                                 # vocabulary pool + daily picker
    └── requirements.txt                         # ask-sdk-core
```

### Intents

| Intent | Purpose |
| --- | --- |
| `LaunchRequest` | Teach today's five words |
| `AMAZON.YesIntent` | Start the practice round |
| `RepeatWordIntent` | Capture the Spanish word the learner says back (`SpanishWord` slot) |
| `AMAZON.RepeatIntent` | Re-read the current word / lesson |
| `AMAZON.NoIntent` / `Stop` / `Cancel` | End politely |
| `AMAZON.HelpIntent` | Explain how the skill works |
| `AMAZON.FallbackIntent` | Handle unrecognised speech |

The `SpanishWord` slot is backed by a `LIST_OF_SPANISH_WORDS` custom type
containing every word in the pool, so Alexa can recognise them when you repeat
them. Answers are matched leniently (case- and accent-insensitive).

## Deploying

You need an [Amazon Developer](https://developer.amazon.com/alexa) account.

### Option A — ASK CLI (recommended)

```bash
npm install -g ask-cli
ask configure

# from the alexa-spanish-tutor/ directory
ask deploy
```

`ask deploy` uploads the interaction model, creates the Lambda from
`lambda/`, and links them. The skill then appears in your Alexa app under
*Your Skills → Dev*.

### Option B — Developer Console (manual)

1. Create a new **Custom** skill, hosting method **Provision your own** (or
   Alexa-hosted Python).
2. **Interaction Model → JSON Editor:** paste
   `skill-package/interactionModels/custom/en-US.json`, then *Build Model*.
3. Create an AWS Lambda (Python 3.9+), upload the contents of `lambda/`
   (with `ask-sdk-core` installed into the deployment package), and set the
   handler to `lambda_function.handler`.
4. Put the Lambda ARN in the skill's **Endpoint**, and add the skill's ID as
   an *Alexa Skills Kit* trigger on the Lambda.
5. Enable **Testing** (Development) and try it on any Echo signed into the
   same account.

## Editing the vocabulary

Edit `lambda/words.py`, then regenerate the interaction model so the new words
are recognised:

```bash
cd lambda
python3 -c "
import json
from words import WORDS
seen=set(); values=[]
for s,_,_ in WORDS:
    if s not in seen:
        seen.add(s); values.append({'name':{'value':s}})
m=json.load(open('../skill-package/interactionModels/custom/en-US.json'))
m['interactionModel']['languageModel']['types'][0]['values']=values
json.dump(m,open('../skill-package/interactionModels/custom/en-US.json','w'),indent=2,ensure_ascii=False)
print('updated', len(values), 'slot values')
"
```

Then rebuild/redeploy the model (`ask deploy`, or *Build Model* in the
console).
