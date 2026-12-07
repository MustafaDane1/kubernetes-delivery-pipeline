// k6 load test for the URL shortener. Ramps up virtual users that mostly follow
// short links (the hot path: one DB update per request) and sometimes create new ones.
// Run with scripts/load-test.sh, or: k6 run -e BASE_URL=http://shortener.localhost scripts/load-test.js

import http from "k6/http";
import { check, sleep } from "k6";

const BASE_URL = __ENV.BASE_URL || "http://shortener.localhost";

export const options = {
  stages: [
    { duration: "1m", target: 40 }, // ramp up
    { duration: "3m", target: 40 }, // hold: the HPA should scale out here
    { duration: "30s", target: 0 }, // ramp down
  ],
  thresholds: {
    http_req_failed: ["rate<0.01"], // under 1% failed requests
    http_req_duration: ["p(95)<500"], // 95% of requests under 500 ms
  },
};

// Runs once before the test: create a pool of short links to follow.
export function setup() {
  const codes = [];
  for (let i = 0; i < 20; i++) {
    const res = http.post(
      `${BASE_URL}/links`,
      JSON.stringify({ url: `https://example.com/page/${i}` }),
      { headers: { "Content-Type": "application/json" } },
    );
    check(res, { "link created": (r) => r.status === 201 });
    codes.push(res.json("code"));
  }
  return { codes };
}

export default function (data) {
  if (Math.random() < 0.1) {
    const res = http.post(
      `${BASE_URL}/links`,
      JSON.stringify({ url: `https://example.com/new/${Date.now()}` }),
      { headers: { "Content-Type": "application/json" } },
    );
    check(res, { "create: 201": (r) => r.status === 201 });
  } else {
    const code = data.codes[Math.floor(Math.random() * data.codes.length)];
    // redirects: 0 -> check the 302 itself instead of loading example.com.
    const res = http.get(`${BASE_URL}/${code}`, { redirects: 0 });
    check(res, { "redirect: 302": (r) => r.status === 302 });
  }
  sleep(0.1);
}
