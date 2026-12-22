# Unit Testing Lab — Test Design Table (A Plus)

هذا الملف يوثق حالات الاختبار (Normal / Boundary / Invalid) الموجودة في `test_unit_lab.py`.

## 1. Password Policy (`validate_password_strength`)
| Test Case | Type | Input | Expected Result |
|---|---|---|---|
| Valid strong password | Normal | `StrongP@ss1` | `[]` (no errors) |
| Exact 8 characters | Boundary | `Aa1!aaaa` | `[]` (no errors) |
| Long valid password | Normal | `MySecure#2026Pass!` | `[]` (no errors) |
| Empty password | Invalid | `""` | Error containing `8 characters` |
| 7 characters | Boundary | `Aa1!aaa` | Error containing `8 characters` |
| Missing uppercase | Invalid | `alllower1!` | Error containing `uppercase` |
| Missing lowercase | Invalid | `ALLUPPER1!` | Error containing `lowercase` |
| Missing digit | Invalid | `NoDigits!!` | Error containing `digit` |
| Missing symbol | Invalid | `NoSymbol123` | Error containing `special character` |

## 2. Brute Force Protection (`brute_force.py`)
| Test Case | Type | Input | Expected Result |
|---|---|---|---|
| Account not locked | Normal | `locked_until=None` | `None` |
| Active lock | Normal | `locked_until=now+2h` | Returns `locked_until` |
| Expired lock | Boundary | `locked_until=now-1m` | `None` |
| Failed attempt below max | Normal | `failed=0` | `attempts=1, locked_until=None` |
| Reaches `MAX_ATTEMPTS` | Boundary | `failed=2` | `attempts=3`, locked for 4h |
| Attempt after lock expired | Boundary | `failed=3, locked_until=now-5m` | Resets to `attempts=1, locked_until=None` |
| Reset after login success | Normal | `failed=3, locked_until=now+4h` | `failed=0, locked_until=None` |

## 3. Password Hashing (`hashing.py`)
| Test Case | Type | Input | Expected Result |
|---|---|---|---|
| Hash format check | Normal | `StrongPass1!` | `iterations$salt$hash` (64 hex chars) |
| Verify matching password | Normal | `StrongPass1!` | `True` |
| Verify wrong password | Invalid | `WrongPass1!` | `False` |
| `constant_time_equals` | Normal/Boundary/Invalid | equal / diff / empty / diff length | `True` / `False` / `True` / `False` |

## Run Command
```bash
cd backend
.venv/bin/pytest tests/unit_testing/test_unit_lab.py -v
```
With coverage (requires `pytest-cov`):
```bash
.venv/bin/pytest tests/unit_testing/test_unit_lab.py --cov=app.information_security.password_policy --cov=app.information_security.brute_force --cov=app.information_security.hashing --cov-report=term-missing
```
