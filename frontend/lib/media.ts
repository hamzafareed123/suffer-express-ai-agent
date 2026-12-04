export type BusClassInfo = {
  label: string;
  image: string;
  tagline: string;
  amenities: string[];
  badgeClass: string;
};

const BUS_CLASS_MAP: Record<string, BusClassInfo> = {
  executive: {
    label: "Executive",
    image: "/images/coach-executive.jpg",
    tagline: "Plush reclining leather seats, Wi-Fi, USB charging & complimentary refreshment",
    amenities: ["Reclining Leather", "Free Wi-Fi", "USB Charging", "Refreshments"],
    badgeClass: "bg-emerald-950 text-emerald-50",
  },
  business: {
    label: "Business",
    image: "/images/coach-business.jpg",
    tagline: "Ergonomic 2+2 seating with generous legroom, AC & seatback power",
    amenities: ["Reclining Seats", "USB Charging", "Climate AC"],
    badgeClass: "bg-primary/10 text-primary",
  },
  standard: {
    label: "Standard",
    image: "/images/hero-coach.jpg",
    tagline: "Comfortable air-conditioned intercity travel with 20 kg luggage allowance",
    amenities: ["Climate AC", "20kg Luggage", "Direct Route"],
    badgeClass: "bg-slate-100 text-slate-700",
  },
};

export function getBusClassInfo(busType: string): BusClassInfo {
  const normalized = busType.trim().toLowerCase();
  return BUS_CLASS_MAP[normalized] ?? {
    label: busType,
    image: "/images/hero-coach.jpg",
    tagline: "Reliable air-conditioned intercity coach travel",
    amenities: ["Climate AC", "20kg Luggage"],
    badgeClass: "bg-slate-100 text-slate-700",
  };
}

export const CITY_IMAGE_MAP: Record<string, { image: string; caption: string }> = {
  islamabad: { image: "/images/city-islamabad.jpg", caption: "Margalla foothills & capital terminals" },
  rawalpindi: { image: "/images/city-islamabad.jpg", caption: "Twin city hub & Pir Wadhai terminal" },
  lahore: {
    image: "https://images.unsplash.com/photo-1772380043258-c768a6b09691?auto=format&fit=crop&fm=jpg&q=82&w=1100",
    caption: "Thokar Niaz Baig & Kalma Chowk departures",
  },
  karachi: { image: "/images/city-karachi.jpg", caption: "Sohrab Goth & Gulshan-e-Iqbal express" },
  abbottabad: { image: "/images/city-north.jpg", caption: "Scenic Hazara & northern valley express" },
  muzaffarabad: { image: "/images/city-north.jpg", caption: "Mountain gateway & valley routes" },
  mirpur: { image: "/images/city-north.jpg", caption: "AJK express departures" },
};

export function getCityImage(city: string): { image: string; caption: string } {
  const key = city.trim().toLowerCase();
  return CITY_IMAGE_MAP[key] ?? {
    image: "/images/hero-coach.jpg",
    caption: "Direct intercity terminal service",
  };
}

export const FLEET_GALLERY = [
  {
    key: "executive",
    title: "Executive Class Cabin",
    subtitle: "Premium comfort",
    description: "Wide reclining leather seats, cabin Wi-Fi, USB charging at every seat, and onboard refreshments for long motorway stretches.",
    image: "/images/coach-executive.jpg",
    highlights: ["Reclining leather", "Wi-Fi & USB", "Snack box"],
  },
  {
    key: "business",
    title: "Business Class Coach",
    subtitle: "Smart everyday value",
    description: "Ergonomic 2+2 cushioned seating with generous legroom, climate control, and spacious overhead luggage compartments.",
    image: "/images/coach-business.jpg",
    highlights: ["2+2 spacious layout", "Power outlets", "Climate control"],
  },
  {
    key: "motorway",
    title: "Express Motorway Fleet",
    subtitle: "Safety & punctuality",
    description: "Modern emerald-and-white coaches operating daily across M-1, M-2, and major national intercity corridors.",
    image: "/images/hero-coach.jpg",
    highlights: ["GPS tracked", "Trained captains", "24/7 support"],
  },
  {
    key: "scenic",
    title: "Scenic Long-Haul Routes",
    subtitle: "Nationwide network",
    description: "Connecting 16 major cities from coastal Karachi to Islamabad and northern mountain gateways.",
    image: "https://images.unsplash.com/photo-1786545638192-2f2827f4d771?auto=format&fit=crop&fm=jpg&q=82&w=1100",
    highlights: ["16 cities", "Direct terminals", "20kg free bag"],
  },
  {
    key: "daylight",
    title: "Reliable Terminal Departures",
    subtitle: "On-time boarding",
    description: "Dedicated boarding gates and pickup points with instant QR e-tickets and terminal counter assistance.",
    image: "https://images.unsplash.com/photo-1771021109395-19820e58291a?auto=format&fit=crop&fm=jpg&q=82&w=1100",
    highlights: ["QR boarding pass", "30 min check-in", "Online & cash"],
  },
  {
    key: "highland",
    title: "Northern Valley Express",
    subtitle: "Hill & valley connections",
    description: "Frequent daily connections toward Abbottabad, Muzaffarabad, and Mirpur with smooth terminal transfers.",
    image: "/images/city-north.jpg",
    highlights: ["Daily schedules", "Scenic highways", "Reserved seats"],
  },
];

export const DESTINATIONS_SHOWCASE = [
  {
    city: "Islamabad",
    from: "Lahore",
    image: "/images/city-islamabad.jpg",
    tag: "Capital Express · 4h 30m",
    description: "Direct motorway service to Faizabad Terminal & Zero Point.",
  },
  {
    city: "Lahore",
    from: "Islamabad",
    image: "https://images.unsplash.com/photo-1772380043258-c768a6b09691?auto=format&fit=crop&fm=jpg&q=82&w=1100",
    tag: "M-2 Motorway · 4h 30m",
    description: "Frequent departures to Thokar Niaz Baig & Kalma Chowk.",
  },
  {
    city: "Karachi",
    from: "Lahore",
    image: "/images/city-karachi.jpg",
    tag: "Overnight Luxury · 16h",
    description: "Executive & Business coaches to Sohrab Goth Terminal.",
  },
  {
    city: "Abbottabad",
    from: "Islamabad",
    image: "/images/city-north.jpg",
    tag: "Hazara Express · 2h 30m",
    description: "Comfortable gateway rides toward Abbottabad & Muzaffarabad.",
  },
];
