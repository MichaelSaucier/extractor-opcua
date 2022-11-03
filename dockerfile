FROM telegraf:1.23.4
ADD output_tstore output_tstore

# for now we are patching in the nightly build from 10/31 (until 1.25 is released on docker)
ADD telegraf /usr/bin/telegraf
ADD health.sh health.sh
ADD opcua.conf /etc/telegraf/telegraf.conf
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD ./health.sh
