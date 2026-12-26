package com.example.saas;

public record AdCreative(
        String adId,
        String advertiser,
        String headline,
        String description,
        String callToAction,
        String clickUrl,
        String slot,
        boolean simulated) {
}
