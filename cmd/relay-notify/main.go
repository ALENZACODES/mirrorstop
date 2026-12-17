// relay-notify posts a rider/trusted-contact alert to the configured relay.
// The credential is an OpenShell placeholder (openshell:resolve:env:...);
// the real value is substituted by the OpenShell proxy only at the bound
// endpoint, so the sandbox never holds it.
//
// Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"strings"

	"mirrorstop/internal/wire"
)

func main() {
	url := flag.String("url", wire.Env("MIRRORSTOP_RELAY_URL", "http://host.openshell.internal:18083/v1/alerts"), "relay endpoint")
	msg := flag.String("message", "MIRRORSTOP: staying on to the turnback; exiting by the opposite platform lift.", "alert text")
	rider := flag.String("rider", "demo-rider", "rider id")
	status := flag.Bool("status", false, "read-only GET <relay>/v1/status (no credential, no alert)")
	flag.Parse()
	res := wire.Result{Tool: "relay-notify", URL: *url}
	if *status {
		u := strings.TrimSuffix(*url, "/v1/alerts") + "/v1/status"
		res.URL = u
		code, out, err := wire.Do("GET", u, nil, map[string]string{"Accept": "application/json"})
		res.HTTPStatus = code
		if err != nil {
			res.Error = err.Error()
			wire.Emit(res)
		}
		var parsed interface{}
		if json.Unmarshal(out, &parsed) == nil {
			res.Data = parsed
		}
		res.OK = code == 200
		wire.Emit(res)
		return // read-only status probe never falls through to the alert POST
	}
	tok := wire.Env("MIRRORSTOP_RELAY_TOKEN", "")
	if tok == "" {
		res.Error = "no relay credential attached (expected an OpenShell provider placeholder)"
		wire.Emit(res)
	}
	if !strings.HasPrefix(tok, "openshell:resolve:") {
		res.Error = "refusing: relay credential is a raw value, not an OpenShell placeholder"
		wire.Emit(res)
	}
	body, _ := json.Marshal(map[string]string{"rider": *rider, "message": *msg, "kind": "trusted_contact_alert"})
	code, out, err := wire.Do("POST", *url, body, map[string]string{
		"Content-Type":  "application/json",
		"Authorization": "Bearer " + tok,
	})
	res.HTTPStatus = code
	if err != nil {
		res.Error = err.Error()
		wire.Emit(res)
	}
	var parsed interface{}
	if json.Unmarshal(out, &parsed) == nil {
		res.Data = parsed
	} else {
		res.Data = fmt.Sprintf("%.300s", out)
	}
	res.OK = code >= 200 && code < 300
	if !res.OK {
		res.Error = fmt.Sprintf("relay refused or blocked: status %d", code)
	}
	wire.Emit(res)
}
