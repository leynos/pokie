Feature: Ratify pokie's compiler and execution contracts
  The project owner ratifies scope, input ownership, control transfer,
  binding visibility, and finalization against executable evidence.

  Scenario: Every contract area is ratified
    Given the repository ratification register
    When the register is audited against the repository evidence
    Then the verdict is "ratified"
    And every contract area has an accepted owner verdict

  Scenario: A pending owner verdict blocks ratification
    Given a register that audits as ratified
    And the "control-transfer" area verdict is "pending"
    When the register is audited
    Then the verdict is "pending-owner"
    And exactly one finding names "control-transfer"

  Scenario: An amendment without a counterexample is rejected
    Given a register that audits as ratified
    And decision "SCOPE-1" cites no counterexamples
    When the register is audited
    Then the verdict is "revise-evidence"
    And exactly one finding names "SCOPE-1"

  Scenario: A falsifying counterexample demands contract revision
    Given a register that audits as ratified
    And counterexample "CX-17" has effect "falsifies"
    When the register is audited
    Then the verdict is "revise-contracts"

  Scenario: A control that agrees with its witness is vacuous
    Given a register that audits as ratified
    And probe "PRB-SCOPE-DICT" expects the same output as "PRB-SCOPE-MODULE"
    When the register is audited
    Then the verdict is "revise-evidence"
    And exactly one finding names "PRB-SCOPE-DICT"
