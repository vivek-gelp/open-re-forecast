# ramp_alerts

## Purpose
Warn when a state's solar or wind will change by more than a threshold within an hour.

## Inputs
Nowcast and day-ahead outputs.

## Outputs
Alert records; email/Telegram messages.

## How to run and test
Planned.

## Depends on
features/nowcast.

## How it fails
Alert storms: one alert per state per ramp, with a cool-down.

## Owner and status
Claude. Planned (M7).
