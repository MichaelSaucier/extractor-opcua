from transpara.tlogging import get_logger, set_log_level
from app.core.config import settings
from app.core.logo import tlogo
# from imgcat import imgcat

set_log_level(settings.LOG_LEVEL)
logger = get_logger(__name__)

if __name__ == "__main__":
    # imgcat(open("app/static/img/Transpara-Logo-Gray.png"))
    logger.info(tlogo)
    logger.info("========= Executing pre-startup procedures =========")

    logger.info("=============== Pre-startup completed ==============")