/- Finite model of the JSON-RPC tool-call routing boundary. Bool flags
   abstract successful parsing, envelope validity, ID presence, method
   recognition, parameter validity and argument validation. This does not
   prove the Python parser or runtime, and never invokes an external tool. -/

inductive Route where
  | parseError | invalidRequest | silent | unknownMethod | invalidParams | dispatch
  deriving DecidableEq

def route (parsed envelope hasId known params args : Bool) : Route :=
  if !parsed then .parseError
  else if !envelope then .invalidRequest
  else if !hasId then .silent
  else if !known then .unknownMethod
  else if !params || !args then .invalidParams
  else .dispatch

theorem dispatch_requires_every_gate (p e i k v a : Bool) :
    route p e i k v a = .dispatch ↔
      p = true ∧ e = true ∧ i = true ∧ k = true ∧ v = true ∧ a = true := by
  cases p <;> cases e <;> cases i <;> cases k <;> cases v <;> cases a <;> decide

theorem notification_is_silent (k v a : Bool) :
    route true true false k v a = .silent := by
  cases k <;> cases v <;> cases a <;> decide

theorem malformed_input_is_never_dispatched (e i k v a : Bool) :
    route false e i k v a = .parseError := by
  cases e <;> cases i <;> cases k <;> cases v <;> cases a <;> decide

theorem invalid_tool_arguments_are_rejected :
    route true true true true true false = .invalidParams := by decide

#print axioms dispatch_requires_every_gate
#print axioms notification_is_silent
#print axioms malformed_input_is_never_dispatched
#print axioms invalid_tool_arguments_are_rejected
