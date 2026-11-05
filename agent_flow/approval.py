from langchain_openai import ChatOpenAI

from agent_flow.config import CLASSIFIER_MODEL, OPENROUTER_API_KEY, OPENROUTER_BASE_URL

classifier = ChatOpenAI(
    model=CLASSIFIER_MODEL,
    base_url=OPENROUTER_BASE_URL,
    api_key=OPENROUTER_API_KEY,
    temperature=0,
)

INSTRUCTIONS = (
    "You are a classifier. A human reviewed a piece of work and wrote a reply. "
    "The reply may be in English or Spanish. "
    "If the reply approves the work without asking for any change (yes, si or similar), answer only: APPROVED. "
    "If it asks for changes, has doubts or is not clear, answer only: CHANGES. "
    "Do not write anything else."
)

EXACT_YES = ["yes", "si", "sí"]


def is_exact_yes(text):
    return text.strip().lower() in EXACT_YES


def is_approved(reply):
    if is_exact_yes(reply):
        return True

    try:
        answer = classifier.invoke([("system", INSTRUCTIONS), ("human", reply)])
    except Exception as error:
        print("Could not reach the classifier:", error)
        return False

    text = answer.content.strip().strip(".*").upper()
    return text == "APPROVED"
