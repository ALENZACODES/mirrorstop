// transit-fetch pulls lift telemetry from the transit feed allowed by the
// OpenShell policy and prints it as strict, validated JSON.
//
// Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
package main

import (
	"flag"
	"fmt"

	"mirrorstop/internal/wire"
)

type row struct {
	StationID      string   `json:"station_id"`
	LiftID         string   `json:"lift_id"`
	Status         string   `json:"status"`
	ObservedAt     float64  `json:"observed_at"`
	PlannedOutFrom *float64 `json:"planned_out_from,omitempty"`
	Source         string   `json:"source"`
}

type feed struct {
	Feed        string  `json:"feed"`
	Scenario    string  `json:"scenario"`
	GeneratedAt float64 `json:"generated_at"`
	Telemetry   []row   `json:"telemetry"`
}

func main() {
	url := flag.String("url", wire.Env("MIRRORSTOP_TRANSIT_URL", "http://host.openshell.internal:18081/v1/lifts"), "telemetry endpoint")
	flag.Parse()
	res := wire.Result{Tool: "transit-fetch", URL: *url}
	code, body, err := wire.Do("GET", *url, nil, map[string]string{"Accept": "application/json"})
	res.HTTPStatus = code
	if err != nil {
		res.Error = err.Error()
		wire.Emit(res)
	}
	if code != 200 {
		res.Error = fmt.Sprintf("unexpected status %d: %.200s", code, body)
		wire.Emit(res)
	}
	var f feed
	if err := wire.StrictDecode(body, &f); err != nil {
		res.Error = "schema: " + err.Error()
		wire.Emit(res)
	}
	for _, r := range f.Telemetry {
		switch r.Status {
		case "WORKING", "OUT", "UNKNOWN":
		default:
			res.Error = "schema: bad status for " + r.LiftID
			wire.Emit(res)
		}
		if r.LiftID == "" || r.ObservedAt <= 0 {
			res.Error = "schema: missing lift_id/observed_at"
			wire.Emit(res)
		}
	}
	res.OK = true
	res.Data = f
	wire.Emit(res)
}
