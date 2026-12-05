package billing

import (
	"database/sql"
	"errors"
	"math"
)

type Order struct {
	ID         string
	Items      []float64
	Loyal      bool
	CouponCode string
}

var ErrEmptyOrder = errors.New("order must contain at least one item")

// FinalizeOrder computes the final discounted total and persists it.
func FinalizeOrder(db *sql.DB, order Order) (float64, error) {
	if len(order.Items) == 0 {
		return 0, ErrEmptyOrder
	}

	subtotal := 0.0
	for _, price := range order.Items {
		if price < 0 {
			return 0, errors.New("item price cannot be negative")
		}
		subtotal += price
	}

	discount := 0.0
	if order.Loyal {
		discount = 0.10
	}
	if order.CouponCode == "VIP20" && discount < 0.20 {
		discount = 0.20
	}

	total := math.Round(subtotal*(1-discount)*100) / 100

	_, err := db.Exec("UPDATE orders SET total = $1, status = 'finalized' WHERE id = $2", total, order.ID)
	if err != nil {
		return 0, err
	}
	return total, nil
}
