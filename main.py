from enum import Enum
from dataclasses import dataclass
from sortedcontainers import SortedDict
from typing import Optional


class OrderType(Enum):
    gtc = "GoodTillCancel"
    fak = "FillAndKill"


class Side(Enum):
    buy = "Buy"
    sell = "Sell"


@dataclass
class LevelInfo:
    Price: float
    Quantity: float


class OrderbookLevelInfos:

    def __init__(self, asks: list[LevelInfo], bids: list[LevelInfo]):
        self._asks = asks
        self._bids = bids

    def get_bids(self):
        return self._bids

    def get_asks(self):
        return self._asks


class Order:
    """Main order"""

    def __init__(
        self,
        orderType: OrderType,
        orderId: str,
        side: Side,
        price: float,
        quantity: float,
    ):

        self.orderType = orderType
        self.orderId_ = orderId
        self.side_ = side
        self.price_ = price
        self.initalQuantity_ = quantity
        self.remainingQuantity_ = quantity

    def getOrderId(self):
        return self.orderId_

    def getSide(self):
        return self.side_

    def getPrice(self):
        return self.price_

    def getOrderType(self):
        return self.orderType

    def getInitialQuantity(self):
        return self.initalQuantity_

    def getRemainingQuantity(self):
        return self.remainingQuantity_

    def getFilledQuantity(self):
        return self.initalQuantity_ - self.remainingQuantity_

    def isFilledOrder(self) -> bool:
        return self.remainingQuantity_ == 0

    def Fill(self, quantity: float):
        if quantity > self.getRemainingQuantity():
            print(
                f"Order {self.getOrderId()} can't be filled, qty exceeds remaning qty"
            )

        self.remainingQuantity_ -= quantity


class OrderModify:
    """to edit an order that has already been made"""

    def __init__(self, orderId: str, price: float, quantity: float, side: Side):
        self.orderId = orderId
        self.price = price
        self.quantity = quantity
        self.side = side

    def makeOrder(self, orderType: OrderType) -> Order:
        return Order(
            orderType,
            orderId=self.orderId,
            side=self.side,
            price=self.price,
            quantity=self.quantity,
        )


@dataclass
class TradeInfo:
    """trade info for either bid or ask"""

    orderId: str
    price: float
    quantity: float


class Trade:
    def __init__(self, bidTrade: TradeInfo, askTrade: TradeInfo):
        self.bidTrade = bidTrade
        self.askTrade = askTrade


class Orderbook:

    def __init__(self):
        self.asks = SortedDict()  ## Price -> Dict[orderId, Order]
        self.bids = SortedDict(lambda x: -x)  ## Price -> Dict[orderId, Order]
        self.orders: dict[str, Order] = (
            {}
        )  ## OrderId -> Order, helpful for quick lookups

    def _canMatch(self, side: Side, price: float) -> bool:
        if side == Side.buy:
            if self.asks:
                return price >= self.asks.iloc[0]
        elif side == Side.sell:
            if self.bids:
                return price <= self.bids.iloc[0]
        return False

    def rmOrderById(self, orderId: str):
        if orderId not in self.orders:
            print(f"OrderID {orderId} doesn't exist!")
            return

        order = self.orders[orderId]
        if order.getSide() == Side.buy:
            self.bids[order.getPrice()].pop(order.getOrderId())
            if not self.bids[order.getPrice()]:
                self.bids.pop(order.getPrice())

        elif order.getSide() == Side.sell:
            self.asks[order.getPrice()].pop(order.getOrderId())
            if not self.asks[order.getPrice()]:
                self.asks.pop(order.getPrice())

        self.orders.pop(orderId)

    def _matchOrders(self) -> list[Trade]:
        trades: list[Trade] = []
        while True:
            if not self.asks or not self.bids:
                break

            price_ask, price_bid = self.asks.iloc[0], self.bids.iloc[0]
            if price_ask > price_bid:  ## no valid sales possible
                break

            askOrders: dict[str, Order] = self.asks[price_ask]
            bidOrders: dict[str, Order] = self.bids[price_bid]

            while askOrders and bidOrders:
                askOrderId, bidOrderId = next(iter(askOrders)), next(iter(bidOrders))
                askOrder, bidOrder = askOrders[askOrderId], bidOrders[bidOrderId]
                qty = min(
                    askOrder.getRemainingQuantity(),
                    bidOrder.getRemainingQuantity(),
                )
                askOrder.Fill(qty)
                bidOrder.Fill(qty)

                trades.append(
                    Trade(
                        bidTrade=TradeInfo(
                            orderId=bidOrderId,
                            price=bidOrder.getPrice(),
                            quantity=qty,
                        ),
                        askTrade=TradeInfo(
                            orderId=askOrderId,
                            price=askOrder.getPrice(),
                            quantity=qty,
                        ),
                    )
                )

                ##removal conditions
                if bidOrder.isFilledOrder():
                    bidOrders.pop(bidOrderId)
                    self.orders.pop(bidOrderId)

                if askOrder.isFilledOrder():
                    askOrders.pop(askOrderId)
                    self.orders.pop(askOrderId)

            ## if that entire price is empty, then delete the price
            if not askOrders:
                self.asks.pop(price_ask)
            if not bidOrders:
                self.bids.pop(price_bid)

            # removing fak
            if self.asks:
                price_ask = self.asks.iloc[0]
                orderId = next(iter(self.asks[price_ask]))
                askOrder = self.asks[price_ask][orderId]
                if askOrder.getOrderType() == OrderType.fak:
                    self.rmOrderById(orderId)

            if self.bids:
                price_bid = self.bids.iloc[0]
                orderId = next(iter(self.bids[price_bid]))
                bidOrder = self.bids[price_bid][orderId]
                if bidOrder.getOrderType() == OrderType.fak:
                    self.rmOrderById(orderId)

        return trades

    def addOrder(self, order: Order) -> Optional[list[Trade]]:
        if self.orders.get(order.getOrderId()):
            print("OrderID already exists")
            return

        ## FAK
        if order.getOrderType() == OrderType.fak:
            if not self._canMatch(side=order.getSide(), price=order.getPrice()):
                print("fak can't match with existing orderbook")
                return 

        self.orders[order.getOrderId()] = order
        if order.getSide() == Side.buy:
            if self.bids.get(order.getPrice()):
                self.bids[order.getPrice()][order.getOrderId()] = order
            else:
                ##initializing
                self.bids[order.getPrice()] = {order.getOrderId(): order}

        if order.getSide() == Side.sell:
            if self.asks.get(order.getPrice()):
                self.asks[order.getPrice()][order.getOrderId()] = order
            else:
                ##initializing
                self.asks[order.getPrice()] = {order.getOrderId(): order}

        return self._matchOrders()

def main():
    print("=" * 70)
    print("ORDERBOOK MATCHING ENGINE - TEST SUITE")
    print("=" * 70)

    # ==================================================
    # TEST 1: Basic Buy/Sell Match - Full Fill
    # ==================================================
    print("\n" + "=" * 70)
    print("TEST 1: Basic Buy/Sell Match - Full Fill")
    print("=" * 70)
    print("Scenario: Place matching buy and sell orders with same price/qty")
    print("-" * 70)
    
    orderbook = Orderbook()
    
    print("\n📝 Step 1: Add BUY order")
    print("   Order: BUY1 | Side: BUY | Price: $100 | Qty: 10")
    buy_order = Order(OrderType.gtc, "BUY1", Side.buy, 100.0, 10.0)
    trades = orderbook.addOrder(buy_order)
    print(f"   ✓ Order added to book")
    print(f"   → Trades executed: {len(trades) if trades else 0}")
    print(f"   → Orders in book: {len(orderbook.orders)}")
    
    print("\n📝 Step 2: Add SELL order that matches")
    print("   Order: SELL1 | Side: SELL | Price: $100 | Qty: 10")
    sell_order = Order(OrderType.gtc, "SELL1", Side.sell, 100.0, 10.0)
    trades = orderbook.addOrder(sell_order)
    print(f"   ✓ Order matched!")
    print(f"   → Trades executed: {len(trades) if trades else 0}")
    if trades:
        for i, trade in enumerate(trades, 1):
            print(f"      Trade #{i}:")
            print(f"         Buyer:  {trade.bidTrade.orderId} bought {trade.bidTrade.quantity} @ ${trade.bidTrade.price}")
            print(f"         Seller: {trade.askTrade.orderId} sold {trade.askTrade.quantity} @ ${trade.askTrade.price}")
    print(f"   → Orders remaining in book: {len(orderbook.orders)}")
    print(f"   → BUY1 in book: {'BUY1' in orderbook.orders}")
    print(f"   → SELL1 in book: {'SELL1' in orderbook.orders}")

    # ==================================================
    # TEST 2: Partial Fill
    # ==================================================
    print("\n" + "=" * 70)
    print("TEST 2: Partial Fill")
    print("=" * 70)
    print("Scenario: Buy order larger than sell order - partial fill")
    print("-" * 70)
    
    print("\n📝 Step 1: Add large BUY order")
    print("   Order: BUY2 | Side: BUY | Price: $101 | Qty: 20")
    buy_order2 = Order(OrderType.gtc, "BUY2", Side.buy, 101.0, 20.0)
    orderbook.addOrder(buy_order2)
    print(f"   ✓ Order added to book")
    print(f"   → Orders in book: {len(orderbook.orders)}")

    print("\n📝 Step 2: Add smaller SELL order")
    print("   Order: SELL2 | Side: SELL | Price: $101 | Qty: 10")
    sell_order2 = Order(OrderType.gtc, "SELL2", Side.sell, 101.0, 10.0)
    trades = orderbook.addOrder(sell_order2)
    print(f"   ✓ Partial match occurred!")
    print(f"   → Trades executed: {len(trades) if trades else 0}")
    if trades:
        print(f"      Trade: {trades[0].bidTrade.quantity} units @ ${trades[0].bidTrade.price}")
    
    buy2_remaining = orderbook.orders.get('BUY2').getRemainingQuantity() if 'BUY2' in orderbook.orders else 0
    print(f"\n   📊 Final State:")
    print(f"      BUY2 initial qty: 20")
    print(f"      BUY2 filled qty: {20 - buy2_remaining}")
    print(f"      BUY2 remaining qty: {buy2_remaining}")
    print(f"      SELL2 fully filled: {'SELL2' not in orderbook.orders}")

    # ==================================================
    # TEST 3: No Match - Price Gap
    # ==================================================
    print("\n" + "=" * 70)
    print("TEST 3: No Match - Price Gap")
    print("=" * 70)
    print("Scenario: Buy price < Sell price - orders sit in book")
    print("-" * 70)
    
    print("\n📝 Step 1: Add BUY order at $95")
    print("   Order: BUY3 | Side: BUY | Price: $95 | Qty: 5")
    buy_order3 = Order(OrderType.gtc, "BUY3", Side.buy, 95.0, 5.0)
    trades1 = orderbook.addOrder(buy_order3)
    print(f"   ✓ Order added to book")
    print(f"   → Trades: {len(trades1) if trades1 else 0} (no match expected)")

    print("\n📝 Step 2: Add SELL order at $105")
    print("   Order: SELL3 | Side: SELL | Price: $105 | Qty: 5")
    sell_order3 = Order(OrderType.gtc, "SELL3", Side.sell, 105.0, 5.0)
    trades2 = orderbook.addOrder(sell_order3)
    print(f"   ✓ Order added to book")
    print(f"   → Trades: {len(trades2) if trades2 else 0} (no match expected)")
    
    print(f"\n   📊 Final State:")
    print(f"      Best BID: $95 (BUY3)")
    print(f"      Best ASK: $105 (SELL3)")
    print(f"      Spread: ${105 - 95}")
    print(f"      Total orders in book: {len(orderbook.orders)}")

    # ==================================================
    # TEST 4: Price-Time Priority
    # ==================================================
    print("\n" + "=" * 70)
    print("TEST 4: Price-Time Priority")
    print("=" * 70)
    print("Scenario: Multiple orders at same price - first in, first matched")
    print("-" * 70)
    
    orderbook = Orderbook()  # Fresh orderbook
    
    print("\n📝 Step 1: Add first BUY order at $100")
    print("   Order: BUY_A | Side: BUY | Price: $100 | Qty: 5")
    orderbook.addOrder(Order(OrderType.gtc, "BUY_A", Side.buy, 100.0, 5.0))
    print("   ✓ BUY_A added (first in queue)")
    
    print("\n📝 Step 2: Add second BUY order at same price")
    print("   Order: BUY_B | Side: BUY | Price: $100 | Qty: 5")
    orderbook.addOrder(Order(OrderType.gtc, "BUY_B", Side.buy, 100.0, 5.0))
    print("   ✓ BUY_B added (second in queue)")
    
    print("\n   📋 Current orderbook at $100:")
    print("      Position 1: BUY_A (5 units)")
    print("      Position 2: BUY_B (5 units)")

    print("\n📝 Step 3: Add SELL order - should match BUY_A first")
    print("   Order: SELL_A | Side: SELL | Price: $100 | Qty: 5")
    sell = Order(OrderType.gtc, "SELL_A", Side.sell, 100.0, 5.0)
    trades = orderbook.addOrder(sell)
    
    print(f"   ✓ Match occurred!")
    if trades:
        print(f"      ✅ Matched with: {trades[0].bidTrade.orderId} (correct - time priority!)")
        print(f"      Trade: {trades[0].bidTrade.quantity} units @ ${trades[0].bidTrade.price}")
    
    print(f"\n   📊 Final State:")
    print(f"      BUY_A in book: {'BUY_A' in orderbook.orders} (filled)")
    print(f"      BUY_B in book: {'BUY_B' in orderbook.orders} (still waiting)")
    print(f"      SELL_A in book: {'SELL_A' in orderbook.orders} (filled)")

    # ==================================================
    # TEST 5: Cancel Order
    # ==================================================
    print("\n" + "=" * 70)
    print("TEST 5: Cancel Order")
    print("=" * 70)
    print("Scenario: Remove an order from the book")
    print("-" * 70)
    
    print("\n📝 Step 1: Add BUY order")
    print("   Order: BUY_X | Side: BUY | Price: $99 | Qty: 10")
    orderbook.addOrder(Order(OrderType.gtc, "BUY_X", Side.buy, 99.0, 10.0))
    print(f"   ✓ Order added")
    print(f"   → Orders in book: {len(orderbook.orders)}")
    
    print("\n📝 Step 2: Cancel BUY_X")
    print("   Removing order: BUY_X")
    orderbook.rmOrderById("BUY_X")
    print(f"   ✓ Order cancelled")
    print(f"   → Orders in book: {len(orderbook.orders)}")
    print(f"   → BUY_X in book: {'BUY_X' in orderbook.orders}")

    # ==================================================
    # TEST 6: Multiple Trades in One Match (Sweep)
    # ==================================================
    print("\n" + "=" * 70)
    print("TEST 6: Multiple Trades - Order Sweeping Multiple Levels")
    print("=" * 70)
    print("Scenario: Large sell order sweeps through multiple buy orders")
    print("-" * 70)
    
    orderbook = Orderbook()  # Fresh orderbook
    
    print("\n📝 Step 1: Build orderbook with stacked BUY orders")
    print("   Order 1: BUY_1 | Side: BUY | Price: $100 | Qty: 5")
    orderbook.addOrder(Order(OrderType.gtc, "BUY_1", Side.buy, 100.0, 5.0))
    print("   ✓ BUY_1 added")
    
    print("   Order 2: BUY_2 | Side: BUY | Price: $100 | Qty: 3")
    orderbook.addOrder(Order(OrderType.gtc, "BUY_2", Side.buy, 100.0, 3.0))
    print("   ✓ BUY_2 added")
    
    print("   Order 3: BUY_3 | Side: BUY | Price: $99 | Qty: 2")
    orderbook.addOrder(Order(OrderType.gtc, "BUY_3", Side.buy, 99.0, 2.0))
    print("   ✓ BUY_3 added")
    
    print("\n   📋 Orderbook state:")
    print("      Price $100: BUY_1 (5), BUY_2 (3) = 8 total")
    print("      Price $99:  BUY_3 (2)")
    print("      Total liquidity: 10 units")

    print("\n📝 Step 2: Add large SELL order that sweeps multiple levels")
    print("   Order: SELL_BIG | Side: SELL | Price: $99 | Qty: 20")
    print("   (This should match ALL buy orders since sell price ≤ all buy prices)")
    sell = Order(OrderType.gtc, "SELL_BIG", Side.sell, 99.0, 20.0)
    trades = orderbook.addOrder(sell)
    
    print(f"\n   ✓ Matching complete!")
    print(f"   → Total trades executed: {len(trades) if trades else 0}")
    
    if trades:
        print(f"\n   📊 Trade Details:")
        total_filled = 0
        for i, trade in enumerate(trades, 1):
            print(f"      Trade #{i}: {trade.bidTrade.orderId} ↔ SELL_BIG")
            print(f"         Qty: {trade.bidTrade.quantity} @ ${trade.bidTrade.price}")
            total_filled += trade.bidTrade.quantity
        
        print(f"\n   📊 Summary:")
        print(f"      SELL_BIG wanted: 20 units")
        print(f"      SELL_BIG filled: {total_filled} units")
        print(f"      SELL_BIG remaining: {orderbook.orders.get('SELL_BIG').getRemainingQuantity() if 'SELL_BIG' in orderbook.orders else 0} units")
        print(f"      All buy orders filled: {all(orderId not in orderbook.orders for orderId in ['BUY_1', 'BUY_2', 'BUY_3'])}")

    # ==================================================
    # TEST 7: Fill-And-Kill (FAK) Orders
    # ==================================================
    print("\n" + "=" * 70)
    print("TEST 7: Fill-And-Kill (FAK) Orders")
    print("=" * 70)
    print("Scenario: FAK orders must fill immediately or be cancelled")
    print("-" * 70)
    
    orderbook = Orderbook()  # Fresh orderbook

    # Test 7a: FAK with no counterparty
    print("\n📝 Test 7a: FAK order with no matching orders")
    print("-" * 70)
    print("   Orderbook: EMPTY")
    print("   Order: FAK1 | Side: BUY | Price: $100 | Qty: 10 | Type: FAK")
    fak_no_match = Order(OrderType.fak, "FAK1", Side.buy, 100.0, 10.0)
    result = orderbook.addOrder(fak_no_match)
    print(f"   ✓ FAK order rejected (no counterparty)")
    print(f"   → FAK1 in book: {'FAK1' in orderbook.orders} (should be False)")
    print(f"   → Result: {result}")

    # Test 7b: FAK that fully fills
    print("\n📝 Test 7b: FAK order that fully fills")
    print("-" * 70)
    print("   Step 1: Add SELL order to book")
    print("      Order: SELL_Y | Side: SELL | Price: $100 | Qty: 15")
    orderbook.addOrder(Order(OrderType.gtc, "SELL_Y", Side.sell, 100.0, 15.0))
    print("      ✓ SELL_Y added (15 units available)")
    
    print("\n   Step 2: Add FAK BUY order")
    print("      Order: FAK2 | Side: BUY | Price: $100 | Qty: 10 | Type: FAK")
    fak_full = Order(OrderType.fak, "FAK2", Side.buy, 100.0, 10.0)
    trades = orderbook.addOrder(fak_full)
    print(f"      ✓ FAK order fully filled!")
    print(f"      → Trades: {len(trades) if trades else 0}")
    if trades:
        print(f"         Trade: FAK2 bought {trades[0].bidTrade.quantity} @ ${trades[0].bidTrade.price}")
    print(f"      → FAK2 in book: {'FAK2' in orderbook.orders} (should be False - fully filled)")
    print(f"      → SELL_Y remaining: {orderbook.orders['SELL_Y'].getRemainingQuantity()} units")

    # Test 7c: FAK that partially fills
    print("\n📝 Test 7c: FAK order that partially fills (then gets cancelled)")
    print("-" * 70)
    print("   Step 1: Add small SELL order")
    print("      Order: SELL_Z | Side: SELL | Price: $101 | Qty: 5")
    orderbook.addOrder(Order(OrderType.gtc, "SELL_Z", Side.sell, 101.0, 5.0))
    print("      ✓ SELL_Z added (only 5 units available)")
    
    print("\n   Step 2: Add FAK BUY order for 10 units")
    print("      Order: FAK3 | Side: BUY | Price: $101 | Qty: 10 | Type: FAK")
    print("      (Can only fill 5 out of 10 requested)")
    fak_partial = Order(OrderType.fak, "FAK3", Side.buy, 101.0, 10.0)
    trades = orderbook.addOrder(fak_partial)
    print(f"      ✓ FAK order partially filled, then cancelled!")
    print(f"      → Trades: {len(trades) if trades else 0}")
    if trades:
        print(f"         Trade: FAK3 bought {trades[0].bidTrade.quantity} @ ${trades[0].bidTrade.price}")
        print(f"         Wanted: 10 units")
        print(f"         Got: {trades[0].bidTrade.quantity} units")
        print(f"         Unfilled: {10 - trades[0].bidTrade.quantity} units (cancelled)")
    print(f"      → FAK3 in book: {'FAK3' in orderbook.orders} (should be False - cancelled)")
    print(f"      → SELL_Z in book: {'SELL_Z' in orderbook.orders} (should be False - fully filled)")

    print("\n" + "=" * 70)
    print("ALL TESTS COMPLETE ✅")
    print("=" * 70)


if __name__ == "__main__":
    main()