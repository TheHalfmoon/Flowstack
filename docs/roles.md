# Team role dialog for trusted hosts

P078 has an English and Arabic HTML adapter to the [offline membership service](membership.md). Use only in a trusted, already authenticated host. The adapter has no routes, identity provider, browser automation or network dependencies.

1. Keep the bound Scope on the host. Call `roles.render(scope, language="en")` or use `language="ar"`. Replace the host's single role panel with the returned dialog. Viewers, delegated clients and unverified actors receive no editable roster.
2. Intercept form submission in the host. The forms use method dialog and never submit a network request. Collect form data including the clicked submit button. Reject duplicate fields and convert the result to one dictionary of strings. Prevent default submission before opening the next dialog.
3. For the preview form call `markup, handle = roles.preview(scope, fields, language="en")`. Present the returned confirmation dialog and retain the handle privately for this one host view and exact scope object. Never serialize or expose the handle. Discard any previous handle when closing or replacing a panel.
4. For cancellation call `roles.confirm(scope, handle, fields)` with the submitted cancel action. For confirmation, require an independent trusted host gesture and call `roles.confirm(scope, handle, fields, approve=True)`. Never derive approval, the scope or the handle from a form field. Only the correlation ticket and action are accepted. Refresh the panel after completion, expiration, denial or a conflict.

The ticket is single-use with a five-minute monotonic deadline. A valid cancellation or a confirmation attempt consumes it. The host must release unused handles on sign-out. Confirmation checks the acting member and target roster versions before the service checks current authority and the target version in its SQLite transaction. The owner can promote or demote other members. Editors can promote viewers. Demotion revokes delegated writes. No ownership changes are offered.

Run `python -B -m unittest discover -s tests -p test_roles.py -v`. Tests parse real rendered fields and invoke the host adapter over an in-memory membership store. An installed host, verified account session and browser interaction still require separate qualification.
