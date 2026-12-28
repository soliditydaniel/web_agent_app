pragma solidity ^0.8.0;



interface IERC20 {
    function name() external view returns (string memory);

    function symbol() external view returns (string memory);

    function decimals() external view returns (uint8);


    function totalSupply() external view returns (uint256);


    function balanceOf(address account) external view returns (uint256);


    function transfer(address recipient, uint256 amount) external returns (bool);


    function allowance(address owner, address spender) external view returns (uint256);


    function approve(address spender, uint256 amount) external returns (bool);


    function transferFrom(address sender, address recipient, uint256 amount) external returns (bool);


    event Transfer(address indexed from, address indexed to, uint256 value);


    event Approval(address indexed owner, address indexed spender, uint256 value);
}


pragma solidity ^0.8.0;

import "./IERC20.sol";
import "./IReserve.sol";

interface IFrankencoin is IERC20 {
    function suggestMinter(address _minter, uint256 _applicationPeriod, uint256 _applicationFee, string calldata _message) external;

    function registerPosition(address position) external;

    function denyMinter(address minter, address[] calldata helpers, string calldata message) external;

    function reserve() external view returns (IReserve);

    function minterReserve() external view returns (uint256);

    function calculateAssignedReserve(uint256 mintedAmount, uint32 _reservePPM) external view returns (uint256);

    function calculateFreedAmount(uint256 amountExcludingReserve, uint32 reservePPM) external view returns (uint256);

    function equity() external view returns (uint256);

    function isMinter(address minter) external view returns (bool);

    function getPositionParent(address position) external view returns (address);

    function mint(address target, uint256 amount) external;

    function mintWithReserve(address target, uint256 amount, uint32 reservePPM, uint32 feePPM) external;

    function burnFrom(address target, uint256 amount) external;

    function burnWithoutReserve(uint256 amountIncludingReserve, uint32 reservePPM) external;

    function burnFromWithReserve(address payer, uint256 targetTotalBurnAmount, uint32 _reservePPM) external returns (uint256);

    function burnWithReserve(uint256 amountExcludingReserve, uint32 reservePPM) external returns (uint256);

    function coverLoss(address source, uint256 amount) external;

    function collectProfits(address source, uint256 _amount) external;
}


pragma solidity ^0.8.0;

interface ILeadrate {
   function currentRatePPM() external view returns (uint24);
   function currentTicks() external view returns (uint64);
}


pragma solidity ^0.8.0;

import './IERC20.sol';

interface IPosition {
	function hub() external view returns (address);

	function collateral() external view returns (IERC20);

	function minimumCollateral() external view returns (uint256);

	function price() external view returns (uint256);

	function minted() external view returns (uint256);

	function challengedAmount() external view returns (uint256);

	function original() external view returns (address);

	function expiration() external view returns (uint40);

	function cooldown() external view returns (uint40);

	function limit() external view returns (uint256);

	function challengePeriod() external view returns (uint40);

	function start() external view returns (uint40);

	function riskPremiumPPM() external view returns (uint24);

	function reserveContribution() external view returns (uint24);

	function initialize(address parent, uint40 _expiration) external;

	function assertCloneable() external;

	function notifyMint(uint256 mint_) external;

	function notifyRepaid(uint256 repaid_) external;

	function availableForClones() external view returns (uint256);

	function availableForMinting() external view returns (uint256);

	function deny(address[] calldata helpers, string calldata message) external;

	function getUsableMint(uint256 totalMint, bool afterFees) external view returns (uint256);

	function getMintAmount(uint256 usableMint) external view returns (uint256);

	function adjust(uint256 newMinted, uint256 newCollateral, uint256 newPrice) external;

	function adjustPrice(uint256 newPrice) external;

	function mint(address target, uint256 amount) external;

	function calculateCurrentFee() external view returns (uint24);

	function annualInterestPPM() external view returns (uint24);

	function calculateFee(uint256 exp) external view returns (uint24);

	function repay(uint256 amount) external returns (uint256);

	function forceSale(address buyer, uint256 collAmount, uint256 proceeds) external;

	function withdraw(address token, address target, uint256 amount) external;

	function withdrawCollateral(address target, uint256 amount) external;

	function challengeData() external view returns (uint256 liqPrice, uint40 phase);

	function notifyChallengeStarted(uint256 size) external;

	function notifyChallengeAverted(uint256 size) external;

	function notifyChallengeSucceeded(address _bidder, uint256 _size) external returns (address, uint256, uint256, uint32);
}


pragma solidity ^0.8.0;

import "./IERC20.sol";

interface IReserve is IERC20 {
   function invest(uint256 amount, uint256 expected) external returns (uint256);
   function checkQualified(address sender, address[] calldata helpers) external view;
}



pragma solidity ^0.8.0;


contract MathUtil {
    uint256 internal constant ONE_DEC18 = 10 ** 18;


    uint256 internal constant THRESH_DEC18 = 10 ** 6;


    function _cubicRoot(uint256 _v) internal pure returns (uint256) {

        uint256 x = _v > ONE_DEC18 && _v < 10 ** 19 ? (_v - ONE_DEC18) / 3 + ONE_DEC18 : ONE_DEC18;
        uint256 diff;
        do {
            uint256 powX3 = _mulD18(_mulD18(x, x), x);
            uint256 xnew = x * (powX3 + 2 * _v) / (2 * powX3 + _v);
            diff = xnew > x ? xnew - x : x - xnew;
            x = xnew;
        } while (diff > THRESH_DEC18);
        return x;
    }

    function _mulD18(uint256 _a, uint256 _b) internal pure returns (uint256) {
        return (_a * _b) / ONE_DEC18;
    }

    function _divD18(uint256 _a, uint256 _b) internal pure returns (uint256) {
        return (_a * ONE_DEC18) / _b;
    }

    function _power3(uint256 _x) internal pure returns (uint256) {
        return _mulD18(_mulD18(_x, _x), _x);
    }

    function _min(uint256 a, uint256 b) internal pure returns (uint256) {
        return a < b ? a : b;
    }
}









pragma solidity ^0.8.0;


contract Ownable {

    address public owner;

    event OwnershipTransferred(address indexed previousOwner, address indexed newOwner);

    error NotOwner();


    function transferOwnership(address newOwner) public onlyOwner {
        _setOwner(newOwner);
    }


    function _setOwner(address newOwner) internal {
        require(newOwner != address(0x0));
        address oldOwner = owner;
        owner = newOwner;
        emit OwnershipTransferred(oldOwner, newOwner);
    }

    function _requireOwner(address sender) internal view {
        if (owner != sender && owner != address(0x0)) revert NotOwner();
    }

    modifier onlyOwner() {
        _requireOwner(msg.sender);
        _;
    }
}


pragma solidity ^0.8.0;

import './Ownable.sol';
import './MathUtil.sol';

import './IERC20.sol';
import './ILeadrate.sol';
import './IReserve.sol';
import './IFrankencoin.sol';

import './IPosition.sol';


contract Position is Ownable, IPosition, MathUtil {



	uint256 public price;


	uint256 public minted;


	uint256 private totalMinted;

	uint256 public immutable limit;


	uint256 public challengedAmount;


	uint40 public immutable challengePeriod;


	uint40 public immutable start;


	uint40 public cooldown;


	uint40 public expiration;

	bool private closed;


	address public immutable original;


	address public immutable hub;


	IFrankencoin public immutable zchf;


	IERC20 public immutable override collateral;


	uint256 public immutable override minimumCollateral;


	uint24 public immutable riskPremiumPPM;


	uint24 public immutable reserveContribution;

	event MintingUpdate(uint256 collateral, uint256 price, uint256 minted);
	event PositionDenied(address indexed sender, string message);

	error InsufficientCollateral(uint256 needed, uint256 available);
	error TooLate();
	error RepaidTooMuch(uint256 excess);
	error LimitExceeded(uint256 tried, uint256 available);
	error ChallengeTooSmall();
	error Expired(uint40 time, uint40 expiration);
	error Alive();
	error Closed();
	error Hot();
	error Challenged();
	error NotHub();
	error NotOriginal();
	error InvalidExpiration();
	error AlreadyInitialized();

	modifier alive() {
		if (block.timestamp >= expiration) revert Expired(uint40(block.timestamp), expiration);
		_;
	}


	modifier backed() {
		if (isClosed()) revert Closed();
		_;
	}

	modifier expired() {
		if (block.timestamp < expiration) revert Alive();
		_;
	}

	modifier noCooldown() {
		if (block.timestamp <= cooldown) revert Hot();
		_;
	}

	modifier noChallenge() {
		if (challengedAmount > 0) revert Challenged();
		_;
	}

	modifier onlyHub() {
		if (msg.sender != address(hub)) revert NotHub();
		_;
	}

	modifier ownerOrRoller() {
		if (msg.sender != address(IHub(hub).roller())) _requireOwner(msg.sender);
		_;
	}


	constructor(
		address _owner,
		address _hub,
		address _zchf,
		address _collateral,
		uint256 _minCollateral,
		uint256 _initialLimit,
		uint40 _initPeriod,
		uint40 _duration,
		uint40 _challengePeriod,
		uint24 _riskPremiumPPM,
		uint256 _liqPrice,
		uint24 _reservePPM
	) {
		require(_initPeriod >= 3 days);
		_setOwner(_owner);
		original = address(this);
		hub = _hub;
		zchf = IFrankencoin(_zchf);
		collateral = IERC20(_collateral);
		riskPremiumPPM = _riskPremiumPPM;
		reserveContribution = _reservePPM;
		minimumCollateral = _minCollateral;
		challengePeriod = _challengePeriod;
		start = uint40(block.timestamp) + _initPeriod;
		cooldown = start;
		expiration = start + _duration;
		limit = _initialLimit;
		_setPrice(_liqPrice, _initialLimit);
	}


	function initialize(address parent, uint40 _expiration) external onlyHub {
		if (expiration != 0) revert AlreadyInitialized();
		if (_expiration < block.timestamp || _expiration > Position(original).expiration()) revert InvalidExpiration();
		expiration = _expiration;
		price = Position(parent).price();
		_setOwner(hub);
	}


	function assertCloneable() external noChallenge noCooldown alive backed {}


	function notifyMint(uint256 mint_) external {
		if (zchf.getPositionParent(msg.sender) != hub) revert NotHub();
		totalMinted += mint_;
	}

	function notifyRepaid(uint256 repaid_) external {
		if (zchf.getPositionParent(msg.sender) != hub) revert NotHub();
		totalMinted -= repaid_;
	}


	function availableForClones() external view returns (uint256) {

		uint256 potential = (_collateralBalance() * price) / ONE_DEC18;
		uint256 unusedPotential = minted > potential ? 0 : potential - minted;
		if (totalMinted + unusedPotential >= limit) {
			return 0;
		} else {
			return limit - totalMinted - unusedPotential;
		}
	}


	function availableForMinting() public view returns (uint256) {
		if (address(this) == original) {
			return limit - totalMinted;
		} else {
			return Position(original).availableForClones();
		}
	}


	function deny(address[] calldata helpers, string calldata message) external {
		if (block.timestamp >= start) revert TooLate();
		IReserve(zchf.reserve()).checkQualified(msg.sender, helpers);
		_close();
		emit PositionDenied(msg.sender, message);
	}


	function _close() internal {
		closed = true;
	}

	function isClosed() public view returns (bool) {
		return closed;
	}


	function getUsableMint(uint256 totalMint, bool afterFees) public view returns (uint256) {
		if (afterFees) {
			return (totalMint * (1000_000 - reserveContribution - calculateCurrentFee())) / 1000_000;
		} else {
			return (totalMint * (1000_000 - reserveContribution)) / 1000_000;
		}
	}


	function getMintAmount(uint256 usableMint) external view returns (uint256) {
		return usableMint == 0 ? 0 : (usableMint * 1000_000 - 1) / (1000_000 - reserveContribution - calculateCurrentFee()) + 1;
	}


	function adjust(uint256 newMinted, uint256 newCollateral, uint256 newPrice) external onlyOwner {
		uint256 colbal = _collateralBalance();
		if (newCollateral > colbal) {
			collateral.transferFrom(msg.sender, address(this), newCollateral - colbal);
		}

		if (newMinted < minted) {
			zchf.burnFromWithReserve(msg.sender, minted - newMinted, reserveContribution);
			_notifyRepaid(minted - newMinted);
		}
		if (newCollateral < colbal) {
			_withdrawCollateral(msg.sender, colbal - newCollateral);
		}

		if (newMinted > minted) {
			_mint(msg.sender, newMinted - minted, newCollateral);
		}
		if (newPrice != price) {
			_adjustPrice(newPrice);
		}
		emit MintingUpdate(newCollateral, newPrice, newMinted);
	}


	function adjustPrice(uint256 newPrice) public onlyOwner {
		_adjustPrice(newPrice);
		emit MintingUpdate(_collateralBalance(), price, minted);
	}

	function _adjustPrice(uint256 newPrice) internal noChallenge alive backed {
		if (newPrice > price) {
			_restrictMinting(3 days);
		} else {
			_checkCollateral(_collateralBalance(), newPrice);
		}
		_setPrice(newPrice, minted + availableForMinting());
	}

	function _setPrice(uint256 newPrice, uint256 bounds) internal {
		require(newPrice * minimumCollateral <= bounds * ONE_DEC18);
		price = newPrice;
	}

	function _collateralBalance() internal view returns (uint256) {
		return IERC20(collateral).balanceOf(address(this));
	}


	function mint(address target, uint256 amount) public ownerOrRoller {
		uint256 collateralBalance = _collateralBalance();
		_mint(target, amount, collateralBalance);
		emit MintingUpdate(collateralBalance, price, minted);
	}


	function calculateCurrentFee() public view returns (uint24) {
		return calculateFee(expiration);
	}


	function annualInterestPPM() public view returns (uint24) {
		return IHub(hub).rate().currentRatePPM() + riskPremiumPPM;
	}


	function calculateFee(uint256 exp) public view returns (uint24) {
		uint256 time = block.timestamp < start ? start : block.timestamp;
		uint256 timePassed = exp - time;

		uint256 feePPM = (timePassed * annualInterestPPM()) / 365 days;
		return uint24(feePPM > 1000000 ? 1000000 : feePPM);
	}

	function _mint(address target, uint256 amount, uint256 collateral_) internal noChallenge noCooldown alive backed {
		if (amount > availableForMinting()) revert LimitExceeded(amount, availableForMinting());
		Position(original).notifyMint(amount);
		zchf.mintWithReserve(target, amount, reserveContribution, calculateCurrentFee());
		minted += amount;
		_checkCollateral(collateral_, price);
	}

	function _restrictMinting(uint40 period) internal {
		uint40 horizon = uint40(block.timestamp) + period;
		if (horizon > cooldown) {
			cooldown = horizon;
		}
	}


	function repay(uint256 amount) public returns (uint256) {
		IERC20(zchf).transferFrom(msg.sender, address(this), amount);
		uint256 actuallyRepaid = IFrankencoin(zchf).burnWithReserve(amount, reserveContribution);
		_notifyRepaid(actuallyRepaid);
		emit MintingUpdate(_collateralBalance(), price, minted);
		return actuallyRepaid;
	}

	function _notifyRepaid(uint256 amount) internal {
		if (amount > minted) revert RepaidTooMuch(amount - minted);
		Position(original).notifyRepaid(amount);
		minted -= amount;
	}


	function forceSale(address buyer, uint256 collAmount, uint256 proceeds) external onlyHub expired noChallenge {

		uint256 remainingCollateral = _sendCollateral(buyer, collAmount);
		if (minted > 0) {
			uint256 availableReserve = zchf.calculateAssignedReserve(minted, reserveContribution);
			if (proceeds + availableReserve >= minted) {

				uint256 returnedReserve = zchf.burnFromWithReserve(buyer, minted, reserveContribution);
				assert(returnedReserve == availableReserve);

				zchf.transferFrom(buyer, owner, proceeds + returnedReserve - minted);
				_notifyRepaid(minted);
			} else {

				zchf.transferFrom(buyer, address(this), proceeds);
				if (remainingCollateral == 0) {


					zchf.coverLoss(address(this), minted - proceeds);
					zchf.burnWithoutReserve(minted, reserveContribution);
					_notifyRepaid(minted);
				} else {
					uint256 repaid = zchf.burnWithReserve(proceeds, reserveContribution);
					_notifyRepaid(repaid);
				}
			}
		} else {

			zchf.transferFrom(buyer, owner, proceeds);
		}
		emit MintingUpdate(_collateralBalance(), price, minted);
	}


	function withdraw(address token, address target, uint256 amount) external onlyOwner {
		if (token == address(collateral)) {
			withdrawCollateral(target, amount);
		} else {
			uint256 balance = _collateralBalance();
			IERC20(token).transfer(target, amount);
			require(balance == _collateralBalance());
		}
	}


	function withdrawCollateral(address target, uint256 amount) public ownerOrRoller {
		uint256 balance = _withdrawCollateral(target, amount);
		emit MintingUpdate(balance, price, minted);
	}

	function _withdrawCollateral(address target, uint256 amount) internal noChallenge returns (uint256) {
		if (block.timestamp <= cooldown) revert Hot();
		uint256 balance = _sendCollateral(target, amount);
		_checkCollateral(balance, price);
		return balance;
	}

	function _sendCollateral(address target, uint256 amount) internal returns (uint256) {
		if (amount > 0) {

			IERC20(collateral).transfer(target, amount);
		}
		uint256 balance = _collateralBalance();
		if (balance < minimumCollateral) {
			_close();
		}
		return balance;
	}


	function _checkCollateral(uint256 collateralReserve, uint256 atPrice) internal view {
		uint256 relevantCollateral = collateralReserve < minimumCollateral ? 0 : collateralReserve;
		if (relevantCollateral * atPrice < minted * ONE_DEC18)
			revert InsufficientCollateral(relevantCollateral * atPrice, minted * ONE_DEC18);
	}


	function challengeData() external view returns (uint256 liqPrice, uint40 phase) {
		return (price, challengePeriod);
	}

	function notifyChallengeStarted(uint256 size) external onlyHub alive {

		if (size < minimumCollateral && size < _collateralBalance()) revert ChallengeTooSmall();
		if (size == 0) revert ChallengeTooSmall();
		challengedAmount += size;
	}


	function notifyChallengeAverted(uint256 size) external onlyHub {
		challengedAmount -= size;



		_restrictMinting(1 days);
	}


	function notifyChallengeSucceeded(address _bidder, uint256 _size) external onlyHub returns (address, uint256, uint256, uint32) {
		challengedAmount -= _size;
		uint256 colBal = _collateralBalance();
		if (colBal < _size) {
			_size = colBal;
		}
		uint256 repayment = colBal == 0 ? 0 : (minted * _size) / colBal;
		_notifyRepaid(repayment);



		_restrictMinting(3 days);

		uint256 newBalance = _sendCollateral(_bidder, _size);

		emit MintingUpdate(newBalance, price, minted);

		return (owner, _size, repayment, reserveContribution);
	}
}

interface IHub {
	function rate() external view returns (ILeadrate);

	function roller() external view returns (address);
}
