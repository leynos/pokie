Feature: Representative job corpus and decision register
  Pokie's first release must demonstrate filtering, capture validation, and
  aggregation jobs whose outcomes are specified before any interpreter exists.

  Scenario Outline: A representative job's reference reproduces its outcomes
    Given the repository job "<job>"
    When the job's reference implementation runs against every case
    Then every observed outcome matches its expected outcome

    Examples:
      | job                     |
      | filter-error-lines      |
      | filter-complete-rows    |
      | validate-user-records   |
      | aggregate-status-counts |

  Scenario: The repository corpus audit recommends proceeding
    Given the repository job corpus
    And the decision register in docs/decision-register.md
    When the corpus is audited
    Then the audit reports no findings
    And the verdict is "proceed"

  Scenario: A contradiction observation blocks ratification
    Given a temporary copy of the job "validate-user-records"
    And the job records an observation of kind "contradiction"
    When the corpus is audited
    Then the verdict is "revise-contracts"

  Scenario: A job whose expected output is wrong is rejected
    Given a temporary copy of the job "validate-user-records"
    And its "design-example" case expects standard output "1 3" and a newline
    When the job's reference implementation runs against every case
    Then the case "design-example" reports expected "1 3" and observed "1 2"

  Scenario: A stale divergence declaration is reported
    Given a temporary copy of the job "validate-user-records"
    And its awk alternative declares a divergence on "design-example"
    When the job's awk alternative runs against every case
    Then the case "design-example" reports a stale divergence

  Scenario: An alternative that exceeds the time limit is reported
    Given a temporary copy of the job "filter-error-lines"
    And its reference implementation never terminates
    When the job's reference implementation runs with a 0.5 second limit
    Then the case "mixed-levels" reports a timeout

  Scenario: A register missing a question is rejected
    Given the repository job corpus
    And a decision register without the row for "Q5"
    When the corpus is audited
    Then the audit reports that "Q5" has no owner

  Scenario: A register gate naming an unknown roadmap task is rejected
    Given the repository job corpus
    And a decision register whose "Q4" gates include "9.9.9"
    When the corpus is audited
    Then the audit reports that "9.9.9" is not a roadmap task

  Scenario: A malformed job file is rejected with its location
    Given a temporary job file that lacks the key "expected"
    When the corpus is loaded
    Then loading fails naming the job file and the key "expected"
