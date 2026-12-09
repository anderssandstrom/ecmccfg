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
DESC=OCT
supported=1
TYPE=1
SOURCE=0
BITS=32
ABS_BITS=32
DENOM=1048576
POSITION=@p@positionActual01

[part=encoder component=EL7201_RES*]
DESC=Resolver
[part=encoder component=EL7211_RES*]
DESC=Resolver

# Prefer live Info2 inputs; otherwise use live TP input levels (not latch flags).
[part=input opt=1 INFO2=0]
supported=1
FORWARD=@p@binaryInputs01.1
BACKWARD=@p@binaryInputs01.0
[part=input opt=1 INFO2!=0 TP=1]
supported=1
FORWARD=@p@touchProbeStatus01.15
BACKWARD=@p@touchProbeStatus01.7
[part=input opt=0 script=EL7211-9014_STD]
supported=1
FORWARD=@p@binaryInputs01.1
BACKWARD=@p@binaryInputs01.0
[part=input opt=1 INFO2!=0 TP!=1]
reject=EL72xx limits require INFO2=INPUTS, TP=1 or explicit links
