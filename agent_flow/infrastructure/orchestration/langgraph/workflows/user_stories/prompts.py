from agent_flow.domain.story import format_story, numbered

REVIEW_OPTIONS = 'Reply "aprobar" to approve it, "rechazar" to reject it, or write your feedback to refine it.'

MISSING_STORY_MESSAGE = 'All stories are reviewed. Is a story missing? Describe it, or reply "no" to finish.'


def questions_message(questions):
    return (
        "Before writing the user stories I need to clarify:\n"
        + numbered(questions)
        + "\n\nAnswer each question by its number. If you do not know an answer, say so."
    )


def answers_section(questions, answers):
    return "\n\n## Questions answered by the human\n" + numbered(questions) + "\n\nAnswers:\n" + answers


def review_message(story, number, total):
    return f"Story {number} of {total}\n\n" + format_story(story) + "\n\n" + REVIEW_OPTIONS


def question_message(story, question):
    left = len(story["open_questions"])
    return (
        f"Question about {story['id']} ({left} left): {story['i_want']}\n\n"
        + question
        + '\n\nAnswer this question, or reply "no sé" if you do not know (it will stay pending).'
    )
