# Enable optional independent PVT acquisition readback before iocInit.
# MAX_VALUES must be at least MAX_AXES * MAX_SAMPLES for the intended scan.
ecmcConfigOrDie "Cfg.EnablePVTReadback()"
ecmcFileExist("ecmcPVTReadback.db",1,1)
dbLoadRecords("ecmcPVTReadback.db","P=${DB_PREFIX=$(IOC):},MAX_AXES=${MAX_AXES=16},MAX_SAMPLES=${MAX_SAMPLES=4096},MAX_VALUES=${MAX_VALUES=65536},MAX_UPLOAD=${MAX_UPLOAD=196674}")
