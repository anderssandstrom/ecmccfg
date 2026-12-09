channels=1
[part=drive mode=CSV]
supported=1
TYPE=0
CONTROL=@p@driveControl01
STATUS=@p@driveStatus01
SETPOINT=@p@velocitySetpoint01
DENOM=32768
ENABLE=0
ENABLED=1
RESET=1
WARNING=2
REDUCE_TORQUE=2
REDUCE_TORQUE_ENABLE=1
ERROR0=3
ERROR1=13
[part=drive component=EL7037*]
ERROR1=7
ERROR2=13
[part=drive component=EL7047*]
ERROR1=7
ERROR2=13
[part=encoder]
DESC=Openloop
supported=1
TYPE=0
SOURCE=0
BITS=16
ABS_BITS=0
DENOM=12800
POSITION=@p@positionActual01
[part=input]
supported=1
FORWARD=@p@driveStatus01.12
BACKWARD=@p@driveStatus01.11
