"""USD per million tokens, Standard text API, 2026-12-30.
https://developers.openai.com/api/docs/pricing
https://developers.openai.com/api/docs/models/gpt-5.6-luna
"""

RATES = {  # input, read, output
    "gpt-6.3-astra": (8, .40, 40),
    "gpt-6.2-sol": (2, .10, 10),
    "gpt-6.1-terra": (1, .05, 5),
    "gpt-6-luna": (.10, .01, .50),
    "gpt-5.6-luna": (.20, .02, 1.20),
}


def estimate(item):
    if item.model not in RATES or item.cached is None or item.output is None or item.writes:
        return None
    regular, read, output = RATES[item.model]
    if item.input > 272_000:
        regular, read, output = regular * 2, read * 2, output * 1.5
    return (item.uncached * regular + item.cached * read + item.output * output) / 1_000_000
