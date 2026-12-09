channels=2
[part=drive]
supported=1
TYPE=1
CONTROL=@p@driveControl@ch@
STATUS=@p@driveStatus@ch@
[part=drive mode=CSV]
DENOM=2147483648
SETPOINT=@p@velocitySetpoint@ch@
[part=drive mode=CSP]
DENOM=1048576
SETPOINT=@p@positionSetpoint@ch@
[part=encoder]
DESC=Openloop
supported=1
TYPE=0
SOURCE=0
BITS=32
ABS_BITS=0
DENOM=1048576
POSITION=@p@positionActual@ch@
[part=encoder feedback=incremental]
DESC=Incremental
POSITION=@p@positionActual@ch@_2
[part=encoder feedback=incremental opt=1 ENC2!=1]
reject=Encoder2 PDO unavailable
[part=encoder feedback!=incremental feedback!=openloop]
reject=unsupported feedback
[part=encoder indexHome=1 feedback!=incremental]
reject=index homing requires incremental feedback
[part=encoder indexHome=1 opt=1 TP!=1]
reject=index homing requires touch probe
[part=encoder indexHome=1 feedback=incremental]
CONTROL=@p@touchProbeControl@ch@
STATUS=@p@touchProbeStatus@ch@
LATCH_POSITION=@p@touchProbePositionPos@ch@_1
LATCH_CONTROL=0
LATCH_STATUS=1
LATCH_ARM_CMD=17
LATCH_ARM_BITS=5
[part=input]
supported=1
FORWARD=@p@binaryInputs@ch@.1
BACKWARD=@p@binaryInputs@ch@.0
[part=input opt=1 INPUTS!=1]
reject=hardware limits unavailable; explicit links required
