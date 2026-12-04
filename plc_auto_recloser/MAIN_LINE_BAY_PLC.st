(* MAIN_LINE_BAY_PLC - cyclic line-bay program (100 ms task), 225 kV line CB-A *)
PROGRAM MAIN_LINE_BAY_PLC
VAR
    (* inputs from the IED / breaker (hardwired) *)
    IED_TripA AT %IX0.0 : BOOL;
    IED_TripB AT %IX0.1 : BOOL;
    IED_TripC AT %IX0.2 : BOOL;
    IED_Ground AT %IX0.3 : BOOL;
    CB_ClosedA AT %IX0.4 : BOOL;
    CB_ClosedB AT %IX0.5 : BOOL;
    CB_ClosedC AT %IX0.6 : BOOL;
    SyncCheckOK AT %IX0.7 : BOOL;
    LineVoltage AT %IX1.0 : BOOL;
    ResetPB AT %IX1.1 : BOOL;
    (* outputs to breaker coils and SCADA *)
    CB_TripCoilA AT %QX0.0 : BOOL;
    CB_TripCoilB AT %QX0.1 : BOOL;
    CB_TripCoilC AT %QX0.2 : BOOL;
    CB_CloseCoilA AT %QX0.3 : BOOL;
    CB_CloseCoilB AT %QX0.4 : BOOL;
    CB_CloseCoilC AT %QX0.5 : BOOL;
    ScadaLockoutAlarm AT %QX1.0 : BOOL;
    ScadaARInProgress AT %QX1.1 : BOOL;
    ScadaState AT %QW10 : INT;
    ar : FB_AutoRecloser_ANSI79;
    interlockOK : BOOL;
END_VAR

(* interlock: never energize a pole when lockout is active or all poles are already closed *)
interlockOK := NOT ar.Lockout86;

ar(TripA := IED_TripA, TripB := IED_TripB, TripC := IED_TripC, FaultIsGround := IED_Ground,
   PoleClosedA := CB_ClosedA, PoleClosedB := CB_ClosedB, PoleClosedC := CB_ClosedC,
   SyncOK := SyncCheckOK, LineLiveV := LineVoltage, ResetLockout := ResetPB);

CB_TripCoilA := ar.TripPoleA;
CB_TripCoilB := ar.TripPoleB;
CB_TripCoilC := ar.TripPoleC;
CB_CloseCoilA := ar.ClosePoleA AND interlockOK AND NOT CB_ClosedA;
CB_CloseCoilB := ar.ClosePoleB AND interlockOK AND NOT CB_ClosedB;
CB_CloseCoilC := ar.ClosePoleC AND interlockOK AND NOT CB_ClosedC;

ScadaLockoutAlarm := ar.Lockout86;
ScadaARInProgress := ar.RecloseInProgress;
ScadaState := ar.State;
END_PROGRAM
