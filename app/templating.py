from fastapi.templating import Jinja2Templates

from dependencies.csrf import csrf_context

templates = Jinja2Templates(directory="templates", context_processors=[csrf_context])
