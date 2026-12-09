channels=1
[part=drive]
supported=1
TYPE=1
CONTROL=@p@driveControl01
STATUS=@p@driveStatus01
[part=drive mode=CSV]
DENOM=2147483648
SETPOINT=@p@velocitySetpoint01
[part=drive mode=CSP]
DENOM=1048576
SETPOINT=@p@positionSetpoint01
[part=encoder]
supported=1
TYPE=1
SOURCE=0
BITS=32
ABS_BITS=32
DENOM=1048576
POSITION=@p@positionActual01
