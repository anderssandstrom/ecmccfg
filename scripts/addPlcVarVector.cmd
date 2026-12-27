#==============================================================================
# addPlcVarVector.cmd
# Arguments: NAME, PLC_VAR, NELM (must match declaration), [SCOPE], [PLC_VAR_PLC_ID], [DEV], [PORT], [T_SMP_MS], [DB_MACROS]
# Creates writable DEV:NAME and monitored DEV:NAME-RB double arrays.

epicsEnvSet("ECMC_PLC_VAR_DEV", "${DEV=${IOC}}")
epicsEnvSet("ECMC_PLC_VAR_PLC_ID", "${PLC_VAR_PLC_ID=${ECMC_PLC_ID}}")
epicsEnvSet("ECMC_PLC_VAR_SCOPE", "${SCOPE=static}")

ecmcIf("'plcs.' in '${PLC_VAR}'",PLC_VAR_TRUE_1,PLC_VAR_FALSE_1)
${PLC_VAR_TRUE_1}epicsEnvSet("ECMC_PLC_VAR_RESOLVED", "${PLC_VAR}")
#- else
${PLC_VAR_FALSE_1}ecmcIf("'global.' in '${PLC_VAR}'",PLC_VAR_TRUE_2,PLC_VAR_FALSE_2)
${PLC_VAR_TRUE_2}epicsEnvSet("ECMC_PLC_VAR_RESOLVED", "plcs.${PLC_VAR}")
#- else
${PLC_VAR_FALSE_2}ecmcIf("'static.' in '${PLC_VAR}'",PLC_VAR_TRUE_3,PLC_VAR_FALSE_3)
${PLC_VAR_TRUE_3}epicsEnvSet("ECMC_PLC_VAR_RESOLVED", "plcs.plc${ECMC_PLC_VAR_PLC_ID}.${PLC_VAR}")
#- else
${PLC_VAR_FALSE_3}ecmcIf("'${ECMC_PLC_VAR_SCOPE}'='global'",PLC_VAR_TRUE_4,PLC_VAR_FALSE_4)
${PLC_VAR_TRUE_4}epicsEnvSet("ECMC_PLC_VAR_RESOLVED", "plcs.global.${PLC_VAR}")
#- else
${PLC_VAR_FALSE_4}epicsEnvSet("ECMC_PLC_VAR_RESOLVED", "plcs.plc${ECMC_PLC_VAR_PLC_ID}.static.${PLC_VAR}")
ecmcEndIf(PLC_VAR_TRUE_4,PLC_VAR_FALSE_4)
ecmcEndIf(PLC_VAR_TRUE_3,PLC_VAR_FALSE_3)
ecmcEndIf(PLC_VAR_TRUE_2,PLC_VAR_FALSE_2)
ecmcEndIf(PLC_VAR_TRUE_1,PLC_VAR_FALSE_1)

ecmcFileExist("ecmcPlcVarVector.db",1,1)
dbLoadRecords("ecmcPlcVarVector.db","DEV=${ECMC_PLC_VAR_DEV},NAME=${NAME},PLC_VAR=${ECMC_PLC_VAR_RESOLVED},NELM=${NELM},PORT=${PORT=MC_CPU1},ADDR=${ADDR=0},TIMEOUT=${TIMEOUT=1},T_SMP_MS=${T_SMP_MS=1000},DESC='${DESC=}',PREC=${PREC=3},EGU=${EGU=},${DB_MACROS=}")

epicsEnvUnset(ECMC_PLC_VAR_DEV)
epicsEnvUnset(ECMC_PLC_VAR_PLC_ID)
epicsEnvUnset(ECMC_PLC_VAR_SCOPE)
epicsEnvUnset(ECMC_PLC_VAR_RESOLVED)
