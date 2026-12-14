# End-to-end tests for the Brute Force Prevention

## Installation

```
pip install -r requirements_test.txt
playwright install  # installs required browsers
```

## How to run tests

The tests expect the stack from the root `docker-compose.yaml`: the proxy, the handler, Keycloak with
the `test` realm from `keycloak/test/realm-test.json` and Mailpit receiving the notification emails.
The easiest way to run them is

```
docker compose up -d keycloak database mailpit proxy handler
docker compose run --rm e2e-tests
docker compose down
```

The `e2e-tests` container shares the network namespace of the proxy, so the browsers reach it at
`http://localhost:8181`, which is also the Keycloak hostname. Browsers treat `localhost` as a secure
context, which the `DEVICE_FINGERPRINT` cookie needs.

Run `docker compose down` before running the tests again. The notification test needs a device that
is not yet known for its user, and browser fingerprints are stable.

To run the tests directly, use

```
pytest --base-url http://localhost:8181 --slowmo 500
```

Here `--slowmo` is required because the handler needs some time to block devices/IP, and this
makes the automated tests run at a human-like pace.

We support the following custom command line options defined in `tests/conftest.py`

1. `username`: Username of the test user. Defaults to `"testuser"`
2. `password` Password of the test user. Defaults to `"univention"`
3. `num-device-block`: Number of failed login attempts for device block. Defaults to `5`.
4. `num-ip-block`: Number of failed login attempts for IP block. Defaults to `7`.
Must be higher than `num-device-block`
5. `release-duration`: Number of seconds after which blocks are released. Default is `60`.
6. `realm`: Realm to attempt logins against. Defaults to `test`.
7. `mailpit-url`: URL of the Mailpit API. Defaults to `http://mailpit:8025`.

Some other useful supported options:

1. `headed`: Use headed browsers with `--headed`.
2. `slowmo`: Will run things in slow motion e.g. `--slowmo 500`
3. `video`: Will save videos. Options are `on` or `retain-on-failure`. E.g. `--video on`

## Tests

| Test                                                                                                                    | Source                                |
|-------------------------------------------------------------------------------------------------------------------------|---------------------------------------|
| Many failed login with browser A; browser blocked                                                                       | `tests/test_block::test_device_block` |
| Browser A block is released after a minute                                                                              | `tests/test_block::test_device_block` |
| Browser A blocked, but browser B can login                                                                              | `tests/test_block::test_device_block` |
| Many failed logins with browser A and IP X; browser A blocked. more failed logins with browser B and IP X; IP X blocked | `tests/test_block::test_ip_block`     |
| IP X block is released after a minute                                                                                   | `tests/test_block::test_ip_block`     |
| IP X blocked, but IP Y can login                                                                                        | `tests/test_block::test_ip_block`     |
| OIDC API block for IP address                                                                                           | `tests/test_block::test_api_ip_block` |
| Login from a new device sends one notification email with device and session ID                                       | `tests/test_notification::test_new_device_login_notification` |
| Requests are proxied to Keycloak unchanged                                                                              | `tests/test_proxy_routing`            |

## Page objects

We use the [page object pattern](https://martinfowler.com/bliki/PageObject.html)
to represent the Keycloak login form and the block pages of the proxy. The page objects are in `src/pages`.

You can pip install the page objects as a package using

```
pip install -e .
```

While this is not strictly necessary to run the tests (`pytest` finds the necessary
packages using the `[tool.pytest.ini_options]` in `pyproject.toml`), this will
help the IDE in autocompletion etc., and generally improve the development
experience.

We have a [guide on writing Page Objects, tests and fixtures](https://univention.gitpages.knut.univention.de/customers/dataport/team-souvap/testing/e2e-testing-guidelines.html).
