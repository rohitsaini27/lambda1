"""The priority choice that used to run in the n8n IF node.

n8n is temporarily disabled. High takes the high path. Medium and Low take
the normal path. This does not send email.
"""

HIGH_PATH = "HIGH priority"
NORMAL_PATH = "normal priority"


def handling_path(priority: object) -> str | None:
    """Return the path name, or None when there is no usable priority."""

    if not isinstance(priority, str):
        return None
    cleaned = priority.strip().lower()
    if cleaned == "high":
        return HIGH_PATH
    if cleaned in {"medium", "low"}:
        return NORMAL_PATH
    return None
