#!/usr/bin/env python3
"""Wrapper: runs predictor with InfluxDB token set from config file."""
import os, sys, io, importlib.util, configparser

# Read token from influx CLI config
config = configparser.ConfigParser()
config.read(os.path.expanduser("~/.influxdbv2/configs"))
token = config.get("default", "token", fallback="")
os.environ["INFLUX_TOKEN"] = token

spec = importlib.util.spec_from_file_location("predictor_http", "/home/radxa/predictor_http.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
mod.main()
