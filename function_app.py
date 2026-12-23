import logging
import azure.functions as func
from portal import web, store
from ledger import publish

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)
http = func.WsgiMiddleware(web.wsgi_app)


@app.route(route="{*route}", methods=["GET", "POST"])
def route(req: func.HttpRequest, context: func.Context) -> func.HttpResponse:
    return http.handle(req, context)


@app.timer_trigger(schedule="%WAY_CRON%", arg_name="clock",
                   run_on_startup=False, use_monitor=True)
def refresh(clock: func.TimerRequest):
    logging.info("Timer refresh %s", publish(store, "Timer"))
