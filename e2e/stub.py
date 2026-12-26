"""Pause the first assessment until Playwright sees live progress."""

import json
from threading import Event

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import main

resume = Event()
main.BACKEND_URL = "http://127.0.0.1:8101"


def replies(outcome, payout):
    if payout == 420:
        if not resume.wait(20):
            raise TimeoutError
    yield AIMessage(
        content=json.dumps(
            {
                "outcome": outcome,
                "payout": payout,
                "calculation": f"Test payout: {payout}",
                "explanation": f"Review complete. Test result is {outcome}.",
                "section": "Section 3",
            }
        )
    )


def run():
    for index, (result, amount) in enumerate(
        [("approve", 420), ("decline", 0), ("refer", 0), ("approve", 1250)], start=1
    ):
        model = GenericFakeChatModel(messages=replies(result, amount))
        main.run(f"CLM-100{index}", f"test-{index}", model)
