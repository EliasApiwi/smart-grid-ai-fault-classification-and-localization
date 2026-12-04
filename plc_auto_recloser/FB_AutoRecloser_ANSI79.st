(* ============================================================================
   FB_AutoRecloser_ANSI79 - IEC 61131-3 Structured Text
   ANSI 79 single-pole / three-pole auto-reclose, ANSI 25 sync-check permissive,
   ANSI 86 lockout for permanent faults.
   Portable to Siemens TIA Portal (SCL), CODESYS and OpenPLC (standard TON timers).
   ========================================================================== *)
FUNCTION_BLOCK FB_AutoRecloser_ANSI79
VAR_INPUT
    TripA, TripB, TripC       : BOOL;   (* protection trip per phase (from IED) *)
    FaultIsGround             : BOOL;   (* single-phase-to-ground fault *)
    PoleClosedA, PoleClosedB, PoleClosedC : BOOL;  (* breaker pole auxiliary contacts *)
    SyncOK                    : BOOL;   (* ANSI 25 sync-check permissive *)
    LineLiveV                 : BOOL;   (* line voltage present after reclose *)
    ResetLockout              : BOOL;   (* ANSI 86 manual reset *)
    Enable                    : BOOL := TRUE;
END_VAR
VAR_OUTPUT
    TripPoleA, TripPoleB, TripPoleC : BOOL;
    ClosePoleA, ClosePoleB, ClosePoleC : BOOL;
    Lockout86                 : BOOL;
    RecloseInProgress         : BOOL;
    State                     : INT;    (* 0 idle,1 trip,2 dead time,3 close,4 reclaim,5 lockout *)
    ShotCount                 : INT;
END_VAR
VAR_INPUT CONSTANT
    DeadTimeSP    : TIME := T#800ms;    (* single-pole dead time *)
    DeadTimeTP    : TIME := T#1500ms;   (* three-pole dead time *)
    ReclaimTime   : TIME := T#10s;
    SyncWait      : TIME := T#2s;
    MaxShots      : INT  := 1;
END_VAR
VAR
    tDead   : TON;
    tReclm  : TON;
    tSync   : TON;
    singlePole : BOOL;
    anyTrip : BOOL;
    st      : INT := 0;
END_VAR

anyTrip := TripA OR TripB OR TripC;

CASE st OF
    0: (* IDLE / ready *)
        ClosePoleA := FALSE; ClosePoleB := FALSE; ClosePoleC := FALSE;
        RecloseInProgress := FALSE;
        IF Enable AND anyTrip THEN
            singlePole := FaultIsGround AND ((TripA AND NOT TripB AND NOT TripC) OR
                                             (TripB AND NOT TripA AND NOT TripC) OR
                                             (TripC AND NOT TripA AND NOT TripB));
            IF ShotCount >= MaxShots THEN
                st := 5;                                  (* repeat fault within reclaim: lockout *)
            ELSE
                TripPoleA := singlePole AND TripA OR NOT singlePole;
                TripPoleB := singlePole AND TripB OR NOT singlePole;
                TripPoleC := singlePole AND TripC OR NOT singlePole;
                st := 1;
            END_IF;
        ELSIF NOT Enable AND anyTrip THEN
            TripPoleA := TRUE; TripPoleB := TRUE; TripPoleC := TRUE;   (* AR blocked: 3-pole trip *)
        END_IF;

    1: (* poles opening *)
        IF (NOT TripPoleA OR NOT PoleClosedA) AND (NOT TripPoleB OR NOT PoleClosedB) AND (NOT TripPoleC OR NOT PoleClosedC) THEN
            RecloseInProgress := TRUE;
            st := 2;
        END_IF;

    2: (* dead time *)
        tDead(IN := TRUE, PT := SEL(singlePole, DeadTimeTP, DeadTimeSP));
        IF tDead.Q THEN
            tDead(IN := FALSE);
            st := 3;
        END_IF;

    3: (* ANSI 25 sync-check before closing (three-pole only; single-pole bridged by healthy phases) *)
        tSync(IN := TRUE, PT := SyncWait);
        IF singlePole OR SyncOK THEN
            ClosePoleA := TripPoleA; ClosePoleB := TripPoleB; ClosePoleC := TripPoleC;
            TripPoleA := FALSE; TripPoleB := FALSE; TripPoleC := FALSE;
            ShotCount := ShotCount + 1;
            tSync(IN := FALSE);
            st := 4;
        ELSIF tSync.Q THEN
            tSync(IN := FALSE);
            st := 5;                                      (* no sync within SyncWait: lockout *)
        END_IF;

    4: (* reclaim: a new trip during reclaim means a permanent fault *)
        tReclm(IN := TRUE, PT := ReclaimTime);
        IF anyTrip THEN
            tReclm(IN := FALSE);
            st := 5;
        ELSIF tReclm.Q THEN
            tReclm(IN := FALSE);
            ShotCount := 0;
            RecloseInProgress := FALSE;
            ClosePoleA := FALSE; ClosePoleB := FALSE; ClosePoleC := FALSE;
            st := 0;
        END_IF;

    5: (* ANSI 86 lockout: all three poles tripped, manual reset required *)
        Lockout86 := TRUE;
        RecloseInProgress := FALSE;
        ClosePoleA := FALSE; ClosePoleB := FALSE; ClosePoleC := FALSE;
        TripPoleA := TRUE; TripPoleB := TRUE; TripPoleC := TRUE;
        IF ResetLockout AND NOT anyTrip THEN
            Lockout86 := FALSE;
            TripPoleA := FALSE; TripPoleB := FALSE; TripPoleC := FALSE;
            ShotCount := 0;
            st := 0;
        END_IF;
END_CASE;

State := st;
END_FUNCTION_BLOCK
