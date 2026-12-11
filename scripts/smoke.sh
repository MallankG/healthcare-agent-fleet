#!/usr/bin/env bash
# End-to-end smoke test against a running stack (docker compose up).
# Exercises the real FHIR server and Firestore emulator through the HTTP API.
#   API=http://localhost:8000 ./scripts/smoke.sh
set -euo pipefail
API=${API:-http://localhost:8000}
BODY=$(mktemp); trap 'rm -f "$BODY"' EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }
json() { python3 -c "import sys,json; d=json.load(sys.stdin); print($1)"; }
tok() { curl -sf -X POST "$API/dev/login" -H 'content-type: application/json' -d "{\"sub\":\"$1\"}" | json 'd["token"]'; }
# req METHOD PATH TOKEN [BODY] -> prints "STATUS BODY"
req() {
  local out code
  out=$(curl -s -o "$BODY" -w '%{http_code}' -X "$1" "$API$2" -H "Authorization: Bearer $3" -H 'content-type: application/json' ${4:+-d "$4"})
  code=$out; echo "$code $(cat "$BODY")"
}
expect() { [[ "${2%% *}" == "$1" ]] || fail "$3: expected $1, got ${2:0:200}"; echo "ok   $3"; }

for i in $(seq 1 60); do curl -sf -o /dev/null "$API/healthz" && break; sleep 3; done
curl -sf -o /dev/null "$API/healthz" || fail "backend never became healthy"

# Uses people and stock the demo story leaves alone, so it passes with or without demo data.
LENA=$(tok pat-lena); HANA=$(tok pat-hana); KIM=$(tok prac-kim); RUIZ=$(tok prac-ruiz); LEE=$(tok ops-lee); MORA=$(tok ops-mora)

# Booking against the FHIR server
SLOT=$(curl -sf "$API/slots?service=cardiology" -H "Authorization: Bearer $LENA" | json 'd[0]["id"]')
R=$(req POST /appointments "$LENA" "{\"slot_id\":\"$SLOT\"}"); expect 201 "$R" "patient books a slot"
APPT=$(echo "${R#* }" | json 'd["id"]')
expect 409 "$(req POST /appointments "$HANA" "{\"slot_id\":\"$SLOT\"}")" "second patient cannot take the same slot"
expect 404 "$(req DELETE "/appointments/$APPT" "$HANA")" "another patient cannot cancel it"
[[ "$(curl -sf "$API/appointments" -H "Authorization: Bearer $HANA")" == "[]" ]] || fail "hana sees someone's appointments"; echo "ok   appointments are private"

# Referral rule
ORTHO=$(curl -sf "$API/slots?service=orthopedics" -H "Authorization: Bearer $LENA" | json 'd[0]["id"]')
expect 422 "$(req POST /appointments "$LENA" "{\"slot_id\":\"$ORTHO\"}")" "referral-only service is refused without a referral"
expect 201 "$(req POST /clinician/referrals "$RUIZ" '{"patient_id":"pat-lena","service":"orthopedics"}')" "care-team clinician refers"
expect 201 "$(req POST /appointments "$LENA" "{\"slot_id\":\"$ORTHO\"}")" "booking works after the referral"

# Recovery: care team only, escalation reaches the queue, timeline present
expect 404 "$(req POST /clinician/episodes "$KIM" '{"patient_id":"pat-lena","plan_id":"knee-replacement"}')" "outside clinician cannot start a plan"
expect 201 "$(req POST /clinician/episodes "$RUIZ" '{"patient_id":"pat-lena","plan_id":"knee-replacement"}')" "care team starts a plan"
R=$(req POST /recovery/checkins "$LENA" '{"pain":9,"fever":true}'); expect 200 "$R" "patient checks in"
[[ "$(echo "${R#* }" | json 'd["escalated"]')" == "True" ]] || fail "high pain did not escalate"; echo "ok   high pain escalates"
[[ "$(curl -sf "$API/reviews" -H "Authorization: Bearer $RUIZ" | json 'len(d)')" -ge 1 ]] || fail "escalation not in the clinician queue"; echo "ok   escalation in the queue"
[[ "$(curl -sf "$API/recovery" -H "Authorization: Bearer $LENA" | json 'len(d["episodes"][0]["timeline"])')" == "7" ]] || fail "no timeline"; echo "ok   recovery timeline"

# Supply: draft, no self-approval, another person approves, transmitted
R=$(req POST /supply/replenishment "$LEE" '{"item":"gauze-4x4"}'); expect 200 "$R" "ops drafts a replenishment"
REVIEW=$(echo "${R#* }" | json 'd["case"]["review_id"]'); PO=$(echo "${R#* }" | json 'd["case"]["po_id"]')
expect 422 "$(req POST "/reviews/$REVIEW/decision" "$LEE" '{"approve":true}')" "requester cannot approve their own order"
expect 200 "$(req POST "/reviews/$REVIEW/decision" "$MORA" '{"approve":true}')" "a different person approves"
STATUS=$(curl -sf "$API/supply" -H "Authorization: Bearer $LEE" | json "[p['status'] for p in d['purchase_orders'] if p['id']=='$PO'][0]")
[[ "$STATUS" == "transmitted" ]] || fail "order is $STATUS, not transmitted"; echo "ok   order transmitted"

# Audit trail recorded in Firestore
[[ "$(curl -sf "$API/audit?limit=500" -H "Authorization: Bearer $LEE" | json 'len(d)')" -ge 10 ]] || fail "audit log is thin"; echo "ok   audit trail"
echo "smoke test passed"
