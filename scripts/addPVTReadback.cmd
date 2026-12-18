# Enable optional independent PVT acquisition readback before iocInit.
# Compact defaults: 4 axes, 256 points/samples per axis.
# Override MAX_VALUES and MAX_LOAD together with MAX_AXES/MAX_SAMPLES for larger scans.
# MAX_VALUES must accommodate the total acquisition values across all axes.
ecmcConfigOrDie "Cfg.EnablePVTReadback()"
ecmcFileExist("ecmcPVTReadback.db",1,1)
dbLoadRecords("ecmcPVTReadback.db","P=${DB_PREFIX=$(IOC):},MAX_AXES=${MAX_AXES=4},MAX_SAMPLES=${MAX_SAMPLES=256},MAX_VALUES=${MAX_VALUES=1024},MAX_LOAD=${MAX_LOAD=3090}")
