channels=1
[part=encoder]
DESC=Incremental
supported=1
TYPE=0
SOURCE=0
BITS=16
ABS_BITS=0
POSITION=@p@positionActual@ch@
[part=encoder indexHome=1]
CONTROL=@p@encoderControl@ch@
STATUS=@p@encoderStatus@ch@
LATCH_POSITION=@p@encoderLatchPosition@ch@
LATCH_CONTROL=0
LATCH_STATUS=0
LATCH_ARM_CMD=1
LATCH_ARM_BITS=1
[part=encoder script=EL5101_32bit*]
BITS=32
[part=encoder indexHome=1 script=EL5101-0011*]
reject=scalar latch unavailable
