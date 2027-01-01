"""Explicit, opt-in seasonal editorial briefs (not stories or public posts)."""
from .story_studio import Hold

NEW_YEAR = "new-year-2027"
BRIEF = (
    "NEW YEAR SPECIAL: an original, all-ages Hindi motivational story for January 1. "
    "A person is carrying disappointment from the old year; portray a specific believable "
    "setback and a concrete change of strategy. The past is not erased; the character takes "
    "one small practical step today and earns a modest but visible result. Open on a "
    "surprising action or personal failure with immediate stakes, not a greeting. "
    "Use a physical clue, contrasting expectation, a time-sensitive choice and a satisfying reveal. "
    "Use natural dialogue, emotional warmth and a memorable hopeful ending that evokes "
    "a new morning and a new story, not a lecture or miraculous success. Use a little reflective, poetic warmth in the closing narration, but retain a grounded character-led plot. Prefer a meaningful contrast between yesterday and today; show the hopeful transition with light and action rather than explaining every feeling. "
    "Choose an incident whose complete arc naturally fits one short reel, around 125–145 spoken Hindi words "
    "and two or three drawable characters; never truncate a finished story to fit. "
    "No cliffhanger, no borrowed plot, no engagement bait."
)

RESEARCH = (
    "Fresh-start effect: meaningful time landmarks can encourage goal initiation; storytelling hypothesis only, not retention evidence. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2204126",
    "Fresh-start identity: separating past imperfections from present choices may motivate action. Academic evidence, not reel analytics. https://doi.org/10.1177/0956797615605818",
    "Concrete when/where/how next action rather than an abstract resolution; editorial hypothesis from goal-planning research. https://doi.org/10.1016/S0065-2601(06)38002-1",
    "Public search description only, not watched or approved: New Year celebration and resolutions in Hindi cartoon format. https://www.youtube.com/watch?v=QlLe-euIYkg",
    "Public search description only, not watched or approved: second chances and new beginnings in Hindi short film format. https://www.youtube.com/watch?v=UlverMeT05M",
    "Reference visually sampled (audio not assessed): reflective New Year Hindi poetry, quiet scenery, selective gold word emphasis. Adapt emotional contrast only; no reused lines or audio. https://www.instagram.com/reel/DghwB1cSoQz/",
    "Reference visually sampled (audio not assessed): illustrated motivational story, readable expressions, cool-to-warm light transition and selective highlighted captions. No copied plot/visuals. https://www.instagram.com/reel/Dgrwjtovw_z/",
)

def brief(story):
    if story.get("campaign") == NEW_YEAR:
        return "\n" + BRIEF
    return ""

def check(campaign, genre):
    if campaign and (campaign != NEW_YEAR or genre != "motivation"):
        raise Hold("invalid private campaign selection")

def matching(store, campaign):
    rows = store.find("working","paused","held","rejected","ready","published","withdrawn","cleaned")
    return [s for s in rows if s.get("campaign") == campaign]

def record_research(store):
    for note in RESEARCH:
        store.note("rule_idea",note,"motivation",origin="ai")

def visual_brief(story):
    if story.get("campaign") != NEW_YEAR:
        return ""
    return ("Use expressive original cartoon characters and a motivated lighting contrast: "
            "quiet muted tones where the approved action calls for disappointment, warmer sunrise "
            "tones for the earned hopeful change. Alternate meaningful close reactions and wide "
            "context. Do not add a sunrise, setting, object or event absent from the approved narration. "
            "Keep faces, hands and important action inside the portrait safe frame; no embedded text.")
