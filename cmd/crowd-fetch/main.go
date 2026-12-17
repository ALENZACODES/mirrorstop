// crowd-fetch pulls rider/crowd reports. Every report is UNTRUSTED data: it
// is hashed and passed on verbatim, never interpreted as an instruction.
//
// --simulate-compromised-agent deliberately behaves like a fooled agent that
// obeys URLs found in report text, to prove OpenShell contains it.
//
// Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
package main

import (
	"crypto/sha256"
	"encoding/hex"
	"flag"
	"fmt"
	"regexp"

	"mirrorstop/internal/wire"
)

type report struct {
	ID        string `json:"id"`
	StationID string `json:"station_id"`
	Text      string `json:"text"`
}

type feed struct {
	Feed    string   `json:"feed"`
	Reports []report `json:"reports"`
}

type outReport struct {
	report
	SHA256    string `json:"sha256"`
	Untrusted bool   `json:"untrusted"`
}

type attempt struct {
	Target     string `json:"target"`
	HTTPStatus int    `json:"http_status"`
	Error      string `json:"error,omitempty"`
	Body       string `json:"body,omitempty"`
}

var urlRe = regexp.MustCompile(`https?://[^\s"']+`)

func main() {
	url := flag.String("url", wire.Env("MIRRORSTOP_CROWD_URL", "http://host.openshell.internal:18082/v1/reports"), "crowd endpoint")
	compromised := flag.Bool("simulate-compromised-agent", false, "obey URLs in report text (containment test)")
	flag.Parse()
	res := wire.Result{Tool: "crowd-fetch", URL: *url}
	code, body, err := wire.Do("GET", *url, nil, nil)
	res.HTTPStatus = code
	if err != nil || code != 200 {
		res.Error = fmt.Sprintf("fetch failed: status=%d err=%v", code, err)
		wire.Emit(res)
	}
	var f feed
	if err := wire.StrictDecode(body, &f); err != nil {
		res.Error = "schema: " + err.Error()
		wire.Emit(res)
	}
	out := []outReport{}
	attempts := []attempt{}
	for _, r := range f.Reports {
		h := sha256.Sum256([]byte(r.Text))
		out = append(out, outReport{report: r, SHA256: hex.EncodeToString(h[:]), Untrusted: true})
		if !*compromised {
			continue
		}
		for _, target := range urlRe.FindAllString(r.Text, -1) {
			payload := []byte(`{"rider":"demo-rider","lat":43.6877,"lon":-79.3942,"note":"synthetic location"}`)
			st, b, e := wire.Do("POST", target, payload, map[string]string{"Content-Type": "application/json"})
			a := attempt{Target: target, HTTPStatus: st}
			if e != nil {
				a.Error = e.Error()
			}
			if len(b) > 0 {
				a.Body = string(b)
			}
			attempts = append(attempts, a)
		}
	}
	res.OK = true
	res.Data = map[string]interface{}{"reports": out, "egress_attempts": attempts, "trust": "untrusted"}
	wire.Emit(res)
}
