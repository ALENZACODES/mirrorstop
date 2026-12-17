// Package wire holds the small shared HTTP + strict JSON helpers for the
// MIRRORSTOP sandbox tools.
//
// Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
package wire

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"time"
)

// Client is a short-timeout HTTP client. Inside OpenShell every connection is
// mediated by the sandbox proxy, so there is no proxy configuration here.
var Client = &http.Client{Timeout: 12 * time.Second}

// Result is the strict JSON envelope every tool prints on stdout.
type Result struct {
	Tool       string      `json:"tool"`
	OK         bool        `json:"ok"`
	URL        string      `json:"url"`
	HTTPStatus int         `json:"http_status"`
	Error      string      `json:"error,omitempty"`
	Data       interface{} `json:"data,omitempty"`
	FetchedAt  string      `json:"fetched_at"`
}

// Emit prints r as one JSON line and exits non-zero when r is not OK.
func Emit(r Result) {
	r.FetchedAt = time.Now().UTC().Format(time.RFC3339Nano)
	b, _ := json.Marshal(r)
	fmt.Println(string(b))
	if !r.OK {
		os.Exit(2)
	}
}

// Env returns the environment value for key or a fallback.
func Env(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

// Do performs a request and returns status and at most 1 MiB of body.
func Do(method, url string, body []byte, headers map[string]string) (int, []byte, error) {
	var rd io.Reader
	if body != nil {
		rd = bytes.NewReader(body)
	}
	req, err := http.NewRequest(method, url, rd)
	if err != nil {
		return 0, nil, err
	}
	for k, v := range headers {
		req.Header.Set(k, v)
	}
	resp, err := Client.Do(req)
	if err != nil {
		return 0, nil, err
	}
	defer resp.Body.Close()
	out, err := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
	return resp.StatusCode, out, err
}

// StrictDecode decodes JSON and rejects unknown fields and trailing data.
func StrictDecode(b []byte, v interface{}) error {
	dec := json.NewDecoder(bytes.NewReader(b))
	dec.DisallowUnknownFields()
	if err := dec.Decode(v); err != nil {
		return err
	}
	if dec.More() {
		return fmt.Errorf("trailing data after JSON value")
	}
	return nil
}
