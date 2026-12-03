# API Notes

The running OpenAPI UI at `/docs` is authoritative. All routes under `/api` use bearer JWT auth except register and login. Login uses OAuth2 form fields (`username` is the email). Public registration accepts name/email/password and always assigns `VIEWER`. Tokens expire after 45 minutes.

## Auth and users

- `POST /api/auth/register` — create viewer account.
- `POST /api/auth/login` — return access token and profile.
- `GET /api/auth/me`, `POST /api/auth/logout` — current profile and client-side logout acknowledgment.
- `GET /api/users`, `POST /api/users`, `PATCH /api/users/{user_id}/active` — administrator only.

## Cameras and video

- `GET /api/cameras` — authenticated operations roles.
- `POST /api/cameras`, `PATCH /api/cameras/{camera_id}`, `DELETE /api/cameras/{camera_id}` — administrator only; delete deactivates the record.
- `POST /api/cameras/{camera_id}/live/start`, `POST /api/cameras/{camera_id}/live/stop`, `GET /api/cameras/{camera_id}/live/status`, `GET /api/cameras/{camera_id}/live/frame` — admin/officer only; the camera URL is not returned by camera list APIs.
- `GET /api/cameras/{camera_id}/zones`, `POST /api/cameras/{camera_id}/zones` — zones use normalized `[0,1]` frame coordinates; create is administrator-only.
- `POST /api/videos/upload` — multipart `file`, optional `camera_id`; MP4/AVI only, configured byte limit.
- `POST /api/videos/{video_id}/analyze` — queues analysis and returns `202`.
- `GET /api/videos/{video_id}/status`, `GET /api/videos/{video_id}/detections` — job progress and generated candidate alerts.

## Incident lifecycle

- `GET /api/incidents`, `POST /api/incidents`, `GET /api/incidents/{incident_id}`.
- Manual candidate categories include `FIRE`, `SMOKE`, `FIGHTING`, `FALL`, `CROWD`, `RESTRICTED_ENTRY`, `ACCIDENT`, `UNUSUAL_ACTIVITY`, `POTENTIAL_WEAPON`, and `EXPLOSION`; model candidates remain pending review.
- `PATCH /api/incidents/{incident_id}/verify` — reviewer only; optional note.
- `PATCH /api/incidents/{incident_id}/reject` — reviewer only; reason required.
- `PATCH /api/incidents/{incident_id}/severity` — reviewer only; severity and reason required.
- `PATCH /api/incidents/{incident_id}/status` — reviewer may close verified or resolved incident.
- `POST /api/incidents/{incident_id}/notes`, `GET /api/incidents/{incident_id}/history`, `GET /api/incidents/{incident_id}/evidence`.

## Response and notifications

- `GET /api/responders` — reviewer roster with active assignment counts.
- `GET /api/responders/assignments` — current responder's assignments.
- `POST /api/incidents/{incident_id}/assign` — reviewer assigns a verified incident.
- `PATCH /api/assignments/{assignment_id}/status` — assigned responder acknowledges, declines, responds, or resolves.
- `GET /api/notifications`, `PATCH /api/notifications/{notification_id}/read` — account-scoped notifications.
- `GET /api/analytics/dashboard`, `/incidents`, `/severity`, `/locations`, `/response-times` — authenticated aggregate summaries.
- `GET /api/settings/detection`, `PUT /api/settings/detection` — administrator-only persisted confidence, crowd, and frame-interval settings.
- `WS /api/ws/notifications?token=...`, `WS /api/ws/incidents?token=...` — short-lived JWT in query for browser WebSocket auth. Restrict access to trusted origins; query tokens may appear in server logs.

## Error behavior

Validation errors return `422`, missing resources `404`, unauthorized sessions `401`, role violations `403`, invalid state transitions `409`, unsupported video types `415`, oversize uploads `413`, and rate limits `429`. Error details avoid returning internal file paths except failed analysis job status, which includes a bounded diagnostic message.
