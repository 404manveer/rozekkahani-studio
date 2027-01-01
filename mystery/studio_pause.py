"""Owner-controlled hold for the private editorial service.

Keep this explicit and fail closed until the owner requests resumption.
This does not alter saved approvals, rendering, or public publication gates.
"""
REVIEW_PAUSED = True
PAUSE_CODE = "OWNER_REVIEW_PAUSED"
