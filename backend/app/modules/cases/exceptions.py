from app.core.exceptions import Forbidden, NotFound


class CaseNotFound(NotFound):
    detail = "Case not found"


class ReviewerOnlyStage(Forbidden):
    detail = "Only a reviewer can approve or return a case"
