"""The names the two opt-in review settings carry across modules, each spelled once here.

A leaf with no imports, so the project-config registry, the calibration pin, the round driver and the review record
read the same spelling without importing each other.
"""

# the project-config registry slugs the owner sets
NO_SWEEP_SLUG = "reviewNoSweep"
CI_VERIFY_SLUG = "reviewCiVerify"

# the fields of the calibration pin's `reviewSettings` block
PIN_NO_SWEEP = "noSweep"
PIN_CI_VERIFY = "ciVerify"

# the names a review record's `reviewSettings` gives the settings it says were on
RECORD_NO_SWEEP = "noRepositorySweep"
RECORD_CI_VERIFY = "ciVerifyGate"
RECORD_SETTING_NAMES = (RECORD_NO_SWEEP, RECORD_CI_VERIFY)

# the sweep record's `notRun` reason the driver writes, and the record writer selects candidates by, under the no-sweep setting
SWEEP_OFF_BY_SETTING = "off-by-setting"
