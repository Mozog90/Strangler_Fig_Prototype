# 5–7 Minute Video Walkthrough — Speaking Notes

**Target:** ~6 minutes. Your face and screen must remain visible together. Read the short lines naturally rather than racing; pause to show response headers and browser checks. These are target times, not verified video timestamps.

## 0:00–1:30 — Migration strategy and AI audit

**On screen:** `README.md` architecture diagram and `docs/migration-plan.md`.

"For this assignment, I made a small retail application that represents a legacy monolith. It handles users, orders, and inventory in one service. The problem with this setup is that changing one part can affect everything else. I wanted to modernize it gradually instead of rewriting the whole application at once.

I used the Strangler Fig pattern. All requests go through one Nginx gateway. At first, the gateway sends everything to the old application. Then I move inventory into a separate service, while users and orders stay on the old system. This keeps the same public address for customers.

I also checked the AI-generated design for common mistakes. One important issue is data. We can't just assume the new service can keep using the old database forever. My demo gives each service its own SQLite database and has a one-time inventory migration step. That is not live synchronization, so a real system would need change-data capture and careful planning before moving writes. AWS DMS can help with database changes on supported engines, while AWS Application Migration Service is for moving servers, not extracting code into services." 

## 1:30–3:15 — Gateway and live cutover demonstration

**On screen:** PowerShell and dashboard at `http://localhost:8080`.

```powershell
Copy-Item .\gateway\legacy.conf .\gateway\active.conf -Force
docker compose up --build -d
curl.exe -i http://localhost:8080/api/users
curl.exe -i http://localhost:8080/api/orders
curl.exe -i http://localhost:8080/api/inventory
docker compose --profile migration run --rm snapshot
.\scripts\cutover.ps1
curl.exe -i http://localhost:8080/api/inventory
```

"Now I'm going to show the routing. All requests use the same gateway port, 8080. The users and orders routes go to the legacy monolith. At first, inventory is served by that old service too. The response includes a service name so I can see where the request went.

Next I copy the inventory data into the new service's own database. Then I change just the inventory route and reload Nginx. I don't restart the gateway or change the address the customer uses.

Now inventory comes from the modern service and returns its newer JSON format. Users and orders still use the old application. That's the main idea of the Strangler Fig pattern: move one piece at a time." 

## 3:15–5:15 — Browser QA and fault isolation

**On screen:** Browser Network tab, Console, responsive device mode; PowerShell.

```powershell
docker compose stop legacy
curl.exe -i --max-time 5 http://localhost:8080/api/users
curl.exe -i --max-time 5 http://localhost:8080/api/inventory
docker compose start legacy
```

"Here is the dashboard. It shows which service handled each request and how long the request took. In the Network tab, we can see every request goes to localhost port 8080. The browser never connects directly to the internal services.

Now I'll stop the legacy service. The users request should fail with a 502 error because its backend is unavailable. But inventory should still work and return a 200 response from the new service. That proves the extracted domain doesn't depend on the legacy process being alive.

I'll also check the browser console for unexpected errors and resize the page to a mobile screen. The cards should stack so the information is still readable. Finally, I'll start the legacy service again so the environment is restored.

I also tested the routes locally with four integration tests. They passed, but I'll check the Docker results here too rather than assuming they are the same." 

## 5:15–6:15 — Conclusion and modernization principles

**On screen:** Architecture diagram or README audit table.

"The biggest takeaway for me is that modernization doesn't have to mean replacing everything at once. We can keep the old system working while gradually moving features that make sense to separate.

There are still important things to solve in a real migration, especially shared sessions, data ownership, and keeping the new database synchronized with the old one. A successful gateway cutover does not solve those problems by itself.

My approach would be to start with one feature, test it, measure errors and response times, and keep a rollback plan. That reduces risk and lets the business keep delivering features while modernization continues. That's the goal of this prototype."

## Recording checks

- Keep face and slides/terminal visible **simultaneously**.
- Record **5:00–7:00**. A target of 6:15 gives room for commands and pauses.
- Show `X-Served-By` or `served_by` on responses; show the `502` and `200` after stopping legacy.
- Don't claim live CDC, real AWS migration, or production zero downtime.
- Upload **Unlisted** YouTube, verify the URL in an Incognito tab.
- Actual timestamp navigation must be measured from your finished recording, not copied blindly from targets.

## Canvas template

```text
### Week 10 Hands-On Assignment Submission

Live Demo URL: N/A - Local Docker Compose Strangler Topology
GitHub Repository: [paste your repository URL]
Video Demonstration: [paste public/unlisted YouTube link]

Video Timestamps:
0:00 - Modernization Roadmap & AI Strategy Audit
[actual time] - Strangler Fig Prototype: Ingress Gateway Routing Demo
[actual time] - QA Testing: Fault Isolation & Monolith Failure Simulation
[actual time] - Migration Governance & Takeaways
```
