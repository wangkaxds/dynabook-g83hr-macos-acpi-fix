#!/bin/sh
mkdir -p /root/gpe-results
echo "WAIT_REMOVAL $(date -u)"
while [ -e /dev/mmcblk0 ]; do sleep 1; done
echo "REMOVED $(date -u)"
sleep 5
python3 /root/gpe-tools/gpe_sampler.py --label B-removed --seconds 120 --outdir /root/gpe-results >/dev/null 2>&1
python3 /root/gpe-tools/gpe_e3_probe.py --label B-removed --outdir /root/gpe-results --monitor-seconds 5 >/dev/null 2>&1
echo "PHASE_B_DONE $(date -u)"
while [ ! -e /dev/mmcblk0 ]; do sleep 1; done
echo "INSERTED $(date -u)"
sleep 5
python3 /root/gpe-tools/gpe_sampler.py --label C-returned --seconds 120 --outdir /root/gpe-results >/dev/null 2>&1
python3 /root/gpe-tools/gpe_e3_probe.py --label C-returned --outdir /root/gpe-results --monitor-seconds 5 >/dev/null 2>&1
echo "PHASE_C_DONE $(date -u)"
