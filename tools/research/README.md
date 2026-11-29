# Research/phone helpers (not published as runnable tools)

Two small helpers were used for the phone-side read-only capture loop:

- a HID keyboard report writer (`/dev/hidg0`);
- a job/result bridge (TCP 4600/4601).

They are **not published as runnable scripts** in this repository. The bridge
opens unauthenticated network ports and the HID helper writes a device node;
publishing them expands the security-review surface without adding GPE
reproduction value. They remain in the private archive for provenance.

If you are reconstructing the capture loop, use your own audited transport and
keep it localhost-only. Do not run an unauthenticated job server on a shared
network.
