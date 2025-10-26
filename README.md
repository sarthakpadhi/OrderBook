# Orderbook Matching Engine

A simple Python implementation of an orderbook matching engine with price-time priority.

## What is an Orderbook?

An orderbook is a list of buy and sell orders for a financial instrument, organized by price level. It matches buyers and sellers automatically based on price-time priority: best prices get matched first, and at the same price level, earlier orders get matched first.

## Order Types

- **GTC (Good Till Cancel)**: Order remains in the orderbook until fully filled or manually cancelled
- **FAK (Fill And Kill)**: Order must fill immediately against existing orders or be cancelled. Partial fills are executed, but any unfilled portion is cancelled rather than added to the book

## How to Run

```bash
python orderbook.py
```

## Requirements

```bash
pip install sortedcontainers
```

## Test Cases

The `main()` function includes AI-generated test cases covering:
- Basic matching
- Partial fills
- Price-time priority
- Order cancellation
- Multiple price levels
- FAK order behavior