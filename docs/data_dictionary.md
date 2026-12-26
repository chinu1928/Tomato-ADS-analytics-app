# Star Schema Data Dictionary (`docs/data_dictionary.md`)

> Generated from `dbt/models/marts/schema.yml`. Every column across all 3 dimension tables and 4 fact tables is documented and tested.


## `dim_restaurant`
*One row per restaurant with normalized city names and profile metadata.*

| Column | Description | Tests |
| :--- | :--- | :--- |
| `restaurant_id` | Primary key uniquely identifying each restaurant. | `unique`, `not_null` |
| `restaurant_name` | Display name of the restaurant. | `not_null` |
| `city` | Standardized Indian city name (9 launch cities). | `not_null`, `accepted_values` |
| `cuisine` | Primary cuisine category served by the restaurant. | `not_null` |
| `rating` | Customer rating score on a 1.0 to 5.0 scale. | `not_null` |
| `avg_item_price_inr` | Average menu item price in INR. | `not_null` |
| `onboarded_date` | Date the restaurant joined the food delivery platform. | `not_null` |

## `dim_campaign`
*One row per Boost ad campaign configured by a restaurant.*

| Column | Description | Tests |
| :--- | :--- | :--- |
| `campaign_id` | Primary key uniquely identifying each Boost campaign. | `unique`, `not_null` |
| `restaurant_id` | Foreign key linking to dim_restaurant. | `not_null`, `relationships` |
| `city` | Standardized city of the restaurant running the campaign. | `not_null` |
| `cuisine` | Cuisine category of the restaurant running the campaign. | `not_null` |
| `start_date` | Scheduled campaign start date (IST). | `not_null` |
| `end_date` | Scheduled campaign end date (IST); NULL if open-ended. | — |
| `cpc_bid_inr` | Configured cost-per-click bid in INR. | `not_null` |
| `daily_budget_inr` | Configured maximum daily spend cap in INR. | `not_null` |
| `objective` | Campaign marketing objective. | `not_null` |

## `dim_city_day`
*One row per city and calendar date (182 days x 9 cities) with weather, festival, and Boost rollout flags.*

| Column | Description | Tests |
| :--- | :--- | :--- |
| `date` | Calendar date in IST (2026-04-06 to 2026-10-04). | `not_null` |
| `city` | Standardized city name. | `not_null`, `accepted_values` |
| `week_start_date` | Monday start date of the ISO calendar week. | `not_null` |
| `iso_week_num` | ISO-8601 calendar week number of 2026. | `not_null` |
| `dataset_week_num` | 1-indexed week number within the 26-week observation window (1 = 2026-04-06). | `not_null` |
| `day_of_week` | Full English weekday name (Monday through Sunday). | `not_null` |
| `is_weekend` | Boolean flag indicating Saturday or Sunday. | `not_null` |
| `rain_mm` | Recorded daily rainfall in millimeters. | `not_null` |
| `is_rainy_day` | Boolean flag indicating rain_mm > 0. | `not_null` |
| `is_festival` | Boolean flag indicating a regional or national festival/holiday. | `not_null` |
| `festival_name` | Name of the festival when is_festival is true; NULL otherwise. | — |
| `boost_launch_date` | City-specific Boost product launch date (2026-06-01 Wave 1; 2026-07-27 Wave 2). | `not_null` |
| `is_boost_live` | Boolean flag indicating whether Boost had launched in that city on that date. | `not_null` |

## `fct_orders`
*One row per deduplicated order attempt with standardized cities and 24-hour last-click same-restaurant Boost attribution.*

| Column | Description | Tests |
| :--- | :--- | :--- |
| `order_id` | Primary key uniquely identifying each order attempt. | `unique`, `not_null` |
| `restaurant_id` | Foreign key linking to dim_restaurant. | `not_null`, `relationships` |
| `customer_id` | Customer identifier; NULL for 395 anonymous/guest order records. | — |
| `city` | Standardized delivery city name. | `not_null`, `accepted_values` |
| `order_ts` | Order creation timestamp in IST. | `not_null` |
| `order_date` | Calendar date of order creation (IST). | `not_null` |
| `week_start_date` | Monday start date of the order's ISO calendar week. | `not_null` |
| `platform` | Client platform used to place the order (android, ios, web). | `not_null` |
| `app_version` | Client app version string at the time of order. | `not_null` |
| `payment_method` | Payment instrument used (upi, card, wallet, cod). | `not_null` |
| `items_value_inr` | Gross item subtotal (GMV) in INR before delivery fees and discounts. | `not_null` |
| `delivery_fee_inr` | Delivery fee charged in INR. | `not_null` |
| `discount_inr` | Promotional discount applied in INR. | `not_null` |
| `net_order_value_inr` | Net payable order total in INR (items_value_inr + delivery_fee_inr - discount_inr). | `not_null` |
| `status` | Final order attempt outcome (delivered, cancelled, payment_failed). | `not_null`, `accepted_values` |
| `is_delivered` | Boolean flag indicating status = 'delivered'. | `not_null` |
| `is_ad_attributed_24h` | Boolean flag indicating order occurred within 24h after an ad click on the same restaurant by the same customer. | `not_null` |
| `attributed_click_id` | Foreign key to fct_ad_clicks for the last click within 24h prior to order; NULL if unattributed. | `relationships` |
| `attributed_campaign_id` | Foreign key to dim_campaign associated with attributed_click_id; NULL if unattributed. | `relationships` |
| `attributed_click_ts` | Timestamp of the attributed ad click; NULL if unattributed. | — |

## `fct_ad_clicks`
*One row per valid in-flight Boost ad click (excluding pre-campaign-start clicks).*

| Column | Description | Tests |
| :--- | :--- | :--- |
| `click_id` | Primary key uniquely identifying each valid ad click. | `unique`, `not_null` |
| `campaign_id` | Foreign key linking to dim_campaign. | `not_null`, `relationships` |
| `restaurant_id` | Foreign key linking to dim_restaurant. | `not_null`, `relationships` |
| `city` | Standardized city of the advertised restaurant. | `not_null` |
| `customer_id` | Customer identifier of the user who clicked the ad. | `not_null` |
| `click_ts` | Timestamp when the ad click occurred (IST). | `not_null` |
| `click_date` | Calendar date of the ad click (IST). | `not_null` |
| `week_start_date` | Monday start date of the click's ISO calendar week. | `not_null` |
| `platform` | Client platform where the click occurred. | `not_null` |
| `cost_inr` | Actual CPC charge incurred for this click in INR. | `not_null` |

## `fct_ad_delivery`
*One row per campaign and day combining impressions, viewable impressions, valid clicks, actual spend, and budget-capped spend.*

| Column | Description | Tests |
| :--- | :--- | :--- |
| `campaign_id` | Foreign key linking to dim_campaign (composite key campaign_id + date). | `not_null`, `relationships` |
| `restaurant_id` | Foreign key linking to dim_restaurant. | `not_null`, `relationships` |
| `city` | Standardized city of the restaurant. | `not_null` |
| `date` | Calendar date of ad delivery (composite key campaign_id + date). | `not_null` |
| `week_start_date` | Monday start date of the delivery ISO calendar week. | `not_null` |
| `impressions` | Total served ad impressions for the campaign on that date. | `not_null` |
| `viewable_impressions` | Impressions meeting viewability threshold (must be <= impressions). | `not_null` |
| `clicks` | Count of valid in-flight ad clicks for the campaign on that date. | `not_null` |
| `spend_inr` | Total uncapped CPC ad spend in INR for the campaign on that date. | `not_null` |
| `daily_budget_inr` | Configured daily budget cap in INR from dim_campaign. | `not_null` |
| `capped_spend_inr` | Daily spend capped at daily_budget_inr (LEAST(spend_inr, daily_budget_inr)). | `not_null` |
| `is_over_daily_budget` | Boolean flag indicating spend_inr exceeded daily_budget_inr. | `not_null` |

## `fct_sessions`
*One row per city, day, platform, and app version recording user app sessions.*

| Column | Description | Tests |
| :--- | :--- | :--- |
| `city` | Standardized city name. | `not_null`, `accepted_values` |
| `date` | Calendar date in IST. | `not_null` |
| `week_start_date` | Monday start date of the session's ISO calendar week. | `not_null` |
| `platform` | Client platform (android, ios, web). | `not_null` |
| `app_version` | Client app version string. | `not_null` |
| `sessions` | Total recorded app sessions for that city, date, platform, and app version. | `not_null` |
