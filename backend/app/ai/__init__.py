"""The AI engine.

Rule for everything under this package: no imports from FastAPI and none from
`app.modules`. The API, the background workers and the evaluation scripts all
call this code, so it must not depend on any one of them.
"""
